/**
 * 简历相关API服务
 */
import api from './api';

export const resumeService = {
  // 上传简历
  uploadResume: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/resume/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },

  // 获取简历详情
  getResumeDetail: (resumeId) => api.get(`/resume/${resumeId}`),

  // 获取简历列表
  getResumeList: () => api.get('/resume/list'),

  // 删除简历
  deleteResume: (resumeId) => api.delete(`/resume/${resumeId}`),
};
