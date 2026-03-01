# 智能信息系统建模 (Intelligent Information System Modeling) 课程作业
课程名称：智能信息系统建模（sjtu SE 数据智能方向课）
课程号：SE3301
本仓库包含了《智能信息系统建模》课程的三个主要实验/作业项目。每个项目都涵盖了智能信息系统构建、分析和预测的不同方面，从低代码智能工作流自动化、自然语言驱动的图谱系统的端到端构建，再到业务流程日志的深度数据挖掘与序列行为预测。

## 目录结构与作业导航

* **[HW1: 基于 Dify 的智能工作流应用](./hw1)**
  * **简介**：利用大语言模型（LLM）等智能插件构建了内容处理及邮件自动分发的低代码编排工作流（Iteration Workflow）。
  * **快速跳转**：[查看详细 README](./hw1/README.md) | [工作流配置文件](./hw1/dify_workflow.yml)

* **[HW2: 端到端简历分析与知识图谱系统](./hw2)**
  * **简介**：全栈开发基于自然语言处理（NLP）信息提取及 Neo4j 图数据库存储的可视化业务管理系统。利用大语言模型接口及 LTP 进行实体及关系抽取，结合 React 前端进行可视化展示与候选人查询检索。
  * **快速跳转**：[查看详细 README](./hw2/README.md) | [后端 API 服务](./hw2/backend) | [前端可视化界面](./hw2/frontend)

* **[HW3: 流程挖掘与事件行为预测综合任务](./hw3)**
  * **简介**：利用了 HISData2025 日志数据执行标准流程挖掘（Process Mining）提取系统 Petri Net 的拓扑结构（通过 Heuristics, Alpha 等挖掘算法评估），并基于词嵌入技术（Bigram, PMI）与深层长短期记忆网络（LSTM）设计实现了业务系统接续的动态事件链行为预测（Event Chain Inference）。
  * **快速跳转**：[查看详细 README](./hw3/README.md) | [基础流程建模分析](./hw3/discover_models.py) | [深度学习预测模组](./hw3/hw-event_chain)

## 环境与运行 (通用说明)

由于每个作业的技术栈与运行环境差异较大，推荐您进入对应的子目录，详细参阅内部的 README 说明文件并配置对应运行环境：
- **HW1** 依赖 Dify 低代码平台导入 `.yml` 文件即可重现。
- **HW2** 需设置完整的图数据库 `Neo4j`，使用 `Python/FastAPI` 与 `React/Vite` 工具栈构建独立前后端应用，详细部署步骤请前往 [hw2/README.md](./hw2/README.md#2-实现细节)。
- **HW3** 需要依靠 `PM4Py` 或第三方评估库完成 `.xes` 测试过程的模型评估与导出，基于 `Tensorflow/Keras` 等框架安装环境以微调及训练预测神经网络。
