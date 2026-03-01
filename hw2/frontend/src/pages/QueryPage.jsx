/**
 * 查询页面
 */
import { useState, useEffect } from 'react';
import { Card, Form, Select, Button, Table, Space, Tag, message, InputNumber, Checkbox } from 'antd';
import { queryService } from '../services/queryService';
import { graphService } from '../services/graphService';

const QueryPage = () => {
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState([]);
  const [skillOptions, setSkillOptions] = useState([]);
  const [loadingSkills, setLoadingSkills] = useState(false);

  // 加载技能列表
  useEffect(() => {
    loadSkills();
  }, []);

  const loadSkills = async () => {
    setLoadingSkills(true);
    try {
      const response = await graphService.getAllSkills();
      setSkillOptions(response.skills || []);
    } catch (error) {
      console.error('加载技能列表失败:', error);
      message.warning('技能列表加载失败，您仍可手动输入技能');
    } finally {
      setLoadingSkills(false);
    }
  };

  const handleQuery = async (values) => {
    setLoading(true);
    try {
      const payload = {
        skills: values.skills || [],
        min_skill_match: values.min_skill_match ?? (values.skills ? values.skills.length : 0),
        min_experience_count: values.min_experience_count ?? null,
        require_project: values.require_project || false,
      };

      const response = await queryService.queryCandidates(payload);
      setResults(response.results || []);
      message.success(`找到 ${response.total_count} 个匹配的候选人`);
    } catch (error) {
      message.error('查询失败: ' + (error.response?.data?.detail || error.message));
    } finally {
      setLoading(false);
    }
  };

  const columns = [
    {
      title: '姓名',
      dataIndex: ['person', 'name'],
      key: 'name',
    },
    {
      title: '邮箱',
      key: 'email',
      dataIndex: ['person', 'email'],
      render: (value) => value && String(value).trim().length > 0 ? value : '简历未填写',
    },
    {
      title: '电话',
      key: 'phone',
      dataIndex: ['person', 'phone'],
      render: (value) => value && String(value).trim().length > 0 ? value : '简历未填写',
    },
    {
      title: '匹配技能',
      dataIndex: 'matched_skills',
      key: 'matched_skills',
      render: (skills) => (
        <>
          {skills?.map(skill => (
            <Tag color="blue" key={skill}>{skill}</Tag>
          ))}
        </>
      ),
    },
  ];

  return (
    <div style={{ padding: '24px' }}>
      <h1>候选人查询</h1>

      <Card title="综合候选人查询">
        <Form
          form={form}
          layout="vertical"
          onFinish={handleQuery}
        >
          <Form.Item
            label="所需技能"
            name="skills"
            tooltip="可从列表中选择，也可直接输入新技能名称"
          >
            <Select
              mode="tags"
              placeholder="请选择或输入技能（支持搜索）"
              options={skillOptions.map(skill => ({ label: skill, value: skill }))}
              showSearch
              loading={loadingSkills}
              filterOption={(input, option) =>
                option.label.toLowerCase().includes(input.toLowerCase())
              }
              style={{ width: '100%' }}
              maxTagCount="responsive"
            />
          </Form.Item>

          <Form.Item
            label="至少匹配技能数量"
            name="min_skill_match"
            tooltip="候选人至少需要具备多少个所选技能"
          >
            <InputNumber min={1} placeholder="不填则默认为全部匹配" style={{ width: '100%' }} />
          </Form.Item>

          <Form.Item
            label="至少工作/实习经历数量"
            name="min_experience_count"
            tooltip="按 WorkExperience 记录数量近似衡量经历数"
          >
            <InputNumber min={1} placeholder="不限制则留空" style={{ width: '100%' }} />
          </Form.Item>

          <Form.Item name="require_project" valuePropName="checked">
            <Checkbox>必须有项目经验</Checkbox>
          </Form.Item>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit" loading={loading}>
                查询
              </Button>
              <Button onClick={() => form.resetFields()}>
                重置
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Card>

      {results.length > 0 && (
        <Card title="查询结果" style={{ marginTop: '16px' }}>
          <Table
            dataSource={results}
            columns={columns}
            rowKey={(record) => record.person.id}
            loading={loading}
          />
        </Card>
      )}
    </div>
  );
};

export default QueryPage;
