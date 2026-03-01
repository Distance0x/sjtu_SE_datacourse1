/**
 * 知识图谱相关API服务
 */
import api from './api';

export const graphService = {
  // 构建知识图谱
  buildGraph: (resumeId) => api.post(`/knowledge-graph/build/${resumeId}`),

  // 存储到Neo4j
  storeToNeo4j: (resumeId) => api.post(`/knowledge-graph/store/${resumeId}`),

  // 获取指定简历的图谱
  getResumeGraph: (resumeId) => api.get(`/knowledge-graph/${resumeId}`),

  // 获取所有图谱数据
  getAllGraphData: () => api.get('/knowledge-graph/all'),

  // 清空图谱
  clearGraph: () => api.delete('/knowledge-graph/clear'),

  // 获取所有技能列表
  getAllSkills: () => api.get('/knowledge-graph/skills'),
};
