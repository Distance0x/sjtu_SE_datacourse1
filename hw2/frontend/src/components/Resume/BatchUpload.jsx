/**
 * 批量上传简历（支持选择目录、选择多文件），并自动：上传 -> 构建 -> 存储到 Neo4j
 */
import { useRef, useState } from 'react';
import { Upload, Button, message, Progress, Card, Space, List, Typography } from 'antd';
import { InboxOutlined, FolderOpenOutlined, PlayCircleOutlined } from '@ant-design/icons';
import { resumeService } from '../../services/resumeService';
import { graphService } from '../../services/graphService';

const { Dragger } = Upload;

const BATCH_CONCURRENCY = 2;

const BatchUpload = ({ onBatchComplete, onCompleted }) => {
  const [queue, _setQueue] = useState([]); // {file, status, resumeId, error}
  const queueRef = useRef([]);
  const [running, setRunning] = useState(false);
  const [overall, setOverall] = useState({ total: 0, done: 0, success: 0, failed: 0 });

  const setQueue = (updater) => {
    _setQueue(prev => {
      const next = typeof updater === 'function' ? updater(prev) : updater;
      queueRef.current = next;
      return next;
    });
  };

  const beforeUpload = (file, fileList) => {
    const pdfs = fileList.filter(f => f.name.toLowerCase().endsWith('.pdf'));
    if (pdfs.length === 0) {
      message.warning('所选内容中没有 PDF 文件');
      return Upload.LIST_IGNORE;
    }
    // 追加到现有队列，而不是覆盖
    setQueue(prev => {
      const existingUids = new Set(prev.map(it => it.file.uid));
      const appendItems = pdfs
        .filter(f => !existingUids.has(f.uid))
        .map(f => ({ file: f, status: 'pending', resumeId: null, error: null }));
      const next = [...prev, ...appendItems];
      setOverall({
        total: next.length,
        done: 0,
        success: 0,
        failed: 0
      });
      return next;
    });
    return false; // 阻止 antd 默认上传
  };

  const getUid = (it) => it?.file?.uid;
  const updateByUid = (uid, patch) => setQueue(q => q.map(x => (getUid(x) === uid ? { ...x, ...patch } : x)));

  const runPipeline = async (item) => {
    const uid = getUid(item);
    const update = (patch) => updateByUid(uid, patch);
    try {
      update({ status: 'uploading' });
      const up = await resumeService.uploadResume(item.file);
      const resumeId = up.resume_id;
      update({ status: 'building', resumeId });
      await graphService.buildGraph(resumeId);
      update({ status: 'storing' });
      await graphService.storeToNeo4j(resumeId);
      update({ status: 'done' });
      setOverall(o => ({ ...o, done: o.done + 1, success: o.success + 1 }));
    } catch (e) {
      const errMsg = e?.response?.data?.detail || e?.message || '未知错误';
      update({ status: 'error', error: errMsg });
      setOverall(o => ({ ...o, done: o.done + 1, failed: o.failed + 1 }));
    }
  };

  // 原子“领取”下一个待处理任务，避免并发重复领取
  const claimNext = () => {
    const arr = queueRef.current;
    const idx = arr.findIndex(i => i.status === 'pending');
    if (idx === -1) return null;
    const claimed = { ...arr[idx], status: 'queued' };
    const nextArr = [...arr];
    nextArr[idx] = claimed;
    queueRef.current = nextArr;
    _setQueue(nextArr);
    return claimed;
  };

  const start = async () => {
    if (!queue.length) {
      message.info('请先选择 PDF 文件或目录');
      return;
    }
    if (running) return;
    setRunning(true);
    const workers = Array.from({ length: BATCH_CONCURRENCY }).map(async () => {
      while (true) {
        const next = claimNext();
        if (!next) break;
        await runPipeline(next);
      }
    });
    await Promise.all(workers);
    setRunning(false);
    message.success(`批量处理完成：成功 ${overall.success}，失败 ${overall.failed}`);
    // 清空已处理队列，界面干净
    setQueue([]);
    onBatchComplete && onBatchComplete();
    onCompleted && onCompleted();
  };

  const percent = overall.total ? Math.round((overall.done / overall.total) * 100) : 0;

  const uploadProps = {
    name: 'files',
    multiple: true,
    directory: true, // 仅 Chromium 支持，其他浏览器可退化为多选
    beforeUpload,
    showUploadList: false,
  };

  return (
    <Card title="批量上传简历" extra={<Space>
      <Button icon={<PlayCircleOutlined />} type="primary" onClick={start} disabled={!queue.length || running}>
        开始处理
      </Button>
    </Space>}>
      <Space direction="vertical" style={{ width: '100%' }} size="large">
        <Dragger {...uploadProps} disabled={running}>
          <p className="ant-upload-drag-icon">
            <InboxOutlined />
          </p>
          <p className="ant-upload-text">点击或拖拽目录/多个PDF到此</p>
        </Dragger>

        {overall.total > 0 && (
          <div>
            <Progress percent={percent} status={running ? 'active' : (overall.failed ? 'exception' : 'success')} />
            <div style={{ color: '#888', marginTop: 8 }}>
              总计 {overall.total}，已完成 {overall.done}，成功 {overall.success}，失败 {overall.failed}
            </div>
          </div>
        )}

        {queue.length > 0 && (
          <List
            size="small"
            bordered
            dataSource={queue}
            renderItem={(it) => (
              <List.Item
                actions={[
                  <Button
                    key="delete"
                    size="small"
                    danger
                    disabled={running}
                    onClick={() => {
                      const uid = it.file.uid;
                      setQueue(prev => {
                        const next = prev.filter(x => x.file.uid !== uid);
                        const success = next.filter(i => i.status === 'done').length;
                        const failed = next.filter(i => i.status === 'error').length;
                        setOverall({
                          total: next.length,
                          done: success + failed,
                          success,
                          failed
                        });
                        return next;
                      });
                    }}
                  >
                    删除
                  </Button>
                ]}
              >
                <Space>
                  <Typography.Text style={{ width: 260 }} ellipsis>{it.file.name}</Typography.Text>
                  <Typography.Text type={it.status === 'error' ? 'danger' : 'secondary'}>
                    {it.status}
                  </Typography.Text>
                  {it.error && <Typography.Text type="danger">{it.error}</Typography.Text>}
                </Space>
              </List.Item>
            )}
          />
        )}
      </Space>
    </Card>
  );
};

export default BatchUpload;


