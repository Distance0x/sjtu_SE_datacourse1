/**
 * 图谱可视化页面
 */
import { useState } from 'react';
import { Card, Checkbox, Space } from 'antd';
import Graph2D from '../components/KnowledgeGraph/Graph2D';

const GraphPage = () => {
  const [refreshKey, setRefreshKey] = useState(0);
  const [visibleTypes, setVisibleTypes] = useState({
    Skill: true,
    Education: true,
    WorkExperience: true,
    Project: true,
  });

  const handleGraphCleared = () => {
    setRefreshKey(prev => prev + 1);
  };

  return (
    <div style={{ padding: '24px' }}>
      <h1 style={{ marginBottom: '16px' }}>简历知识图谱</h1>

      <Card size="small" style={{ marginBottom: 16 }}>
        <Space wrap>
          <span>节点显示：</span>
          <Checkbox checked disabled>
            Person（始终显示）
          </Checkbox>
          <Checkbox
            checked={visibleTypes.Skill}
            onChange={e => setVisibleTypes(prev => ({ ...prev, Skill: e.target.checked }))}
          >
            Skill
          </Checkbox>
          <Checkbox
            checked={visibleTypes.Education}
            onChange={e => setVisibleTypes(prev => ({ ...prev, Education: e.target.checked }))}
          >
            Education
          </Checkbox>
          <Checkbox
            checked={visibleTypes.WorkExperience}
            onChange={e => setVisibleTypes(prev => ({ ...prev, WorkExperience: e.target.checked }))}
          >
            WorkExperience
          </Checkbox>
          <Checkbox
            checked={visibleTypes.Project}
            onChange={e => setVisibleTypes(prev => ({ ...prev, Project: e.target.checked }))}
          >
            Project
          </Checkbox>
        </Space>
      </Card>
      <Graph2D 
        key={refreshKey} 
        height={600}
        onCleared={handleGraphCleared}
        visibleTypes={visibleTypes}
      />
    </div>
  );
};

export default GraphPage;
