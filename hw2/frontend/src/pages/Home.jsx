/**
 * 首页 - 简历上传 + 统计分析
 */
import { useEffect, useState } from 'react';
import { Row, Col, Card, Statistic, Space, Table, Spin, message, Tabs } from 'antd';
import { 
  FileTextOutlined, 
  NodeIndexOutlined, 
  UserOutlined,
  DatabaseOutlined 
} from '@ant-design/icons';
import BatchUpload from '../components/Resume/BatchUpload';
import { analysisService } from '../services/analysisService';

const Home = () => {
  const truncateText = (text, limit = 100) => {
    if (!text) return '';
    return text.length > limit ? text.slice(0, limit) : text;
  };

  const [loading, setLoading] = useState(false);
  const [stats, setStats] = useState({
    resumeCount: 0,
    totalNodes: 0,
    candidateCount: 0,
    skillTypes: 0,
  });
  const [statistics, setStatistics] = useState(null);
  const [distribution, setDistribution] = useState([]);
  const [disambiguation, setDisambiguation] = useState(null);

  const handleUploadSuccess = () => {
    // 重新拉取统计
    loadStats();
  };
  useEffect(() => {
    loadStats();
  }, []);

  const loadStats = async () => {
    setLoading(true);
    try {
      const [analysis, dist, disReport] = await Promise.all([
        analysisService.getStatistics(),
        analysisService.getEntityDistribution(),
        analysisService.getDisambiguationReport(),
      ]);

      const byType = analysis?.nodes?.by_type || {};
      setStats({
        resumeCount: byType.Person || 0,
        totalNodes: analysis?.nodes?.total_nodes || 0,
        candidateCount: byType.Person || 0,
        skillTypes: byType.Skill || 0,
      });
      setStatistics(analysis);

      // 将实体分布按数量从高到低排序，方便观察主流类型
      const distList = (dist.distribution || []).slice().sort((a, b) => b.count - a.count);
      setDistribution(distList);

      // 实体消歧报告（目前主要针对 Skill）
      setDisambiguation(disReport || null);
    } catch (e) {
      message.error('加载统计失败');
    } finally {
      setLoading(false);
    }
  };

  const columns = [
    {
      title: '实体类型',
      dataIndex: 'type',
      key: 'type',
    },
    {
      title: '数量',
      dataIndex: 'count',
      key: 'count',
      sorter: (a, b) => a.count - b.count,
    },
  ];

  return (
    <div style={{ padding: '24px' }}>
      <Space direction="vertical" size="large" style={{ width: '100%' }}>
        {/* 标题 */}
        <div>
          <h1>简历知识图谱系统</h1>
        </div>

        {/* 统计卡片 */}
        <Row gutter={16}>
          <Col span={6}>
            <Card>
              <Statistic
                title="简历总数"
                value={stats.resumeCount}
                prefix={<FileTextOutlined />}
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic
                title="图谱节点"
                value={stats.totalNodes}
                prefix={<NodeIndexOutlined />}
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic
                title="候选人数"
                value={stats.candidateCount}
                prefix={<UserOutlined />}
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic
                title="技能类型"
                value={stats.skillTypes}
                prefix={<DatabaseOutlined />}
              />
            </Card>
          </Col>
        </Row>

        {/* 批量上传 */}
        <Row gutter={16}>
          <Col span={24}>
            <BatchUpload onBatchComplete={handleUploadSuccess} />
          </Col>
        </Row>

        {/* 统计分析 */}
        {loading ? (
          <div style={{ textAlign: 'center', padding: 50 }}>
            <Spin size="large" />
          </div>
        ) : (
          <Row gutter={16}>
            <Col span={24}>
              <Card title="图谱统计">
                {statistics && (
                  <Tabs
                    defaultActiveKey="nodes"
                    items={[
                      {
                        key: 'nodes',
                        label: '节点统计',
                        children: (
                          <div>
                            <p style={{ marginBottom: 16 }}>
                              <strong>总节点数:</strong> {statistics.nodes.total_nodes}
                            </p>
                            <Table
                              dataSource={Object.entries(statistics.nodes.by_type || {}).map(([type, count]) => ({
                                key: type,
                                type,
                                count,
                              }))}
                              columns={columns}
                              pagination={false}
                              size="small"
                            />
                          </div>
                        )
                      },
                      {
                        key: 'relationships',
                        label: '关系统计',
                        children: (
                          <div>
                            <p style={{ marginBottom: 8 }}>
                              <strong>总关系数:</strong> {statistics.relationships.total_relationships}
                            </p>
                            <Table
                              dataSource={Object.entries(statistics.relationships.by_type || {}).map(([type, count]) => ({
                                key: type,
                                type,
                                count,
                              }))}
                              columns={columns}
                              pagination={false}
                              size="small"
                            />
                          </div>
                        )
                      },
                      {
                        key: 'distribution',
                        label: '实体分布',
                        children: (
                          <Table
                            dataSource={distribution}
                            columns={[
                              {
                                title: '实体类型',
                                dataIndex: 'type',
                                key: 'type',
                              },
                              {
                                title: '数量',
                                dataIndex: 'count',
                                key: 'count',
                                sorter: (a, b) => a.count - b.count,
                              },
                              {
                                title: '占比',
                                key: 'ratio',
                                render: (_, record) => {
                                  const total = statistics?.nodes?.total_nodes || 0;
                                  if (!total) return '-';
                                  const ratio = (record.count / total) * 100;
                                  return `${ratio.toFixed(1)}%`;
                                },
                              },
                            ]}
                            rowKey="type"
                            pagination={false}
                            size="small"
                          />
                        )
                      },
                      {
                        key: 'disambiguation',
                        label: '消歧统计',
                        children: disambiguation && (
                          <div>
                            <p style={{ marginBottom: 8 }}>
                              <strong>运行期消歧:</strong> {disambiguation.runtime_total_disambiguated || 0}
                              <span style={{ marginLeft: 16 }}>
                                <strong>图谱存量消歧:</strong> {disambiguation.graph_total_disambiguated || 0}
                              </span>
                            </p>
                            <p style={{ marginBottom: 16 }}>
                              <strong>合计:</strong>{' '}
                              {(disambiguation.total_disambiguated
                                ?? ((disambiguation.runtime_total_disambiguated || 0)
                                  + (disambiguation.graph_total_disambiguated || 0)))}
                            </p>
                            <Table
                              dataSource={(disambiguation.details || []).map((item, index) => ({
                                key: `${item.type}-${item.standard_name}-${index}`,
                                ...item,
                              }))}
                              columns={[
                                {
                                  title: '实体类型',
                                  dataIndex: 'type',
                                  key: 'type',
                                },
                                {
                                  title: '标准名称',
                                  dataIndex: 'standard_name',
                                  key: 'standard_name',
                                  render: (text) => truncateText(text || ''),
                                },
                                {
                                  title: '归并数量',
                                  dataIndex: 'merged_count',
                                  key: 'merged_count',
                                  sorter: (a, b) => (a.merged_count || 0) - (b.merged_count || 0),
                                },
                                {
                                  title: '原始别名示例',
                                  key: 'original_names',
                                  render: (_, record) => {
                                    const names = record.original_names || [];
                                    if (!names.length) return '-';
                                    const truncatedNames = names.map((name) => truncateText(name || ''));
                                    const preview = truncatedNames.slice(0, 3).join('、');
                                    const display = truncateText(preview);
                                    return truncatedNames.length > 3
                                      ? `${display} 等${names.length}种`
                                      : display;
                                  },
                                },
                              ]}
                              pagination={false}
                              size="small"
                            />
                          </div>
                        )
                      }
                    ]}
                  />
                )}
              </Card>
            </Col>
          </Row>
        )}
      </Space>
    </div>
  );
};

export default Home;
