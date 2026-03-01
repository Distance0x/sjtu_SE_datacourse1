/**
 * 统计分析相关API服务
 */
import api from './api';

export const analysisService = {
  // 获取统计信息
  getStatistics: () => api.get('/analysis/statistics'),

  // 获取实体分布
  getEntityDistribution: () => api.get('/analysis/entity-distribution'),

  // 获取实体消歧报告
  getDisambiguationReport: () => api.get('/analysis/disambiguation-report'),
};
