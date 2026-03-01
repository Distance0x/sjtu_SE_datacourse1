/**
 * 查询相关API服务
 */
import api from './api';

export const queryService = {
  // 按技能查询
  queryBySkills: (data) => api.post('/query/by-skills', data),

  // 综合候选人筛选
  queryCandidates: (data) => api.post('/query/candidates', data),

  // 获取所有人员
  getAllPersons: () => api.get('/query/all-persons'),
};
