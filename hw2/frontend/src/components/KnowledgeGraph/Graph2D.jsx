/**
 * 2D 力导向图（react-force-graph）
 */
import { useEffect, useRef, useState } from 'react';
import { Card, Button, Space, Typography, Spin, Empty, Popconfirm, message } from 'antd';
import { ForceGraph2D } from 'react-force-graph';
import { graphService } from '../../services/graphService';

const Graph2D = ({ height = 560, onCleared, visibleTypes }) => {
  const fgRef = useRef(null);
  const containerRef = useRef(null);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState({ nodes: [], links: [] });
  const [info, setInfo] = useState('');
  const [selectedNode, setSelectedNode] = useState(null);
  const [dims, setDims] = useState({ width: 0, height: 0 });
  const [hoveredNode, setHoveredNode] = useState(null);
  const [highlightNodes, setHighlightNodes] = useState(new Set());
  const [highlightLinks, setHighlightLinks] = useState(new Set());

  const fallbackHeight = typeof height === 'number' ? height : 560;
  const measure = () => {
    if (!containerRef.current) return;
    const el = containerRef.current;
    setDims({ width: Math.floor(el.clientWidth), height: Math.floor(el.clientHeight) || fallbackHeight });
  };

  const load = async () => {
    setLoading(true);
    try {
      const g = await graphService.getAllGraphData();
      const rawNodes = g.nodes.map(n => ({
        id: n.id,
        type: n.type,
        properties: n.properties || {},
        label: getNodeLabel(n)
      }));
      const rawLinks = g.relationships.map(r => ({
        id: r.id,
        source: r.from_node,
        target: r.to_node,
        type: r.type,
        properties: r.properties || {}
      }));
      // 根据可见类型过滤节点与关系：Person 节点始终保留
      const filteredNodes = rawNodes.filter(n => {
        if (n.type === 'Person') return true;
        if (!visibleTypes) return true;
        return !!visibleTypes[n.type];
      });
      const visibleNodeIds = new Set(filteredNodes.map(n => n.id));
      const filteredLinks = rawLinks.filter(l => visibleNodeIds.has(l.source) && visibleNodeIds.has(l.target));

      setData({ nodes: filteredNodes, links: filteredLinks });
      setInfo(`节点数: ${filteredNodes.length} | 关系数: ${filteredLinks.length}`);
      // 稳定后聚焦中心，适度缩放
      setTimeout(() => {
        if (fgRef.current && (dims.width > 0 && (dims.height > 0))) {
          fgRef.current.centerAt(0, 0, 500);
          fgRef.current.zoom(1.5, 500);
        }
      }, 300);
    } catch (e) {
      console.error('加载图谱失败', e);
      setData({ nodes: [], links: [] });
    } finally {
      setLoading(false);
    }
  };

  const handleClear = async () => {
    setLoading(true);
    try {
      await graphService.clearGraph();
      setData({ nodes: [], links: [] });
      setInfo('图谱已清空');
      setSelectedNode(null);
      message.success('已清空图谱数据');
      if (typeof onCleared === 'function') {
        onCleared();
      }
    } catch (e) {
      console.error('清空图谱失败', e);
      message.error('清空失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  // 监听容器尺寸，驱动 ForceGraph2D 自适应 Row/Col
  useEffect(() => {
    if (!containerRef.current) return;
    // 初始测量一次
    measure();
    const ro = new ResizeObserver(entries => {
      for (const entry of entries) {
        const cr = entry.contentRect;
        setDims({ width: Math.floor(cr.width), height: Math.floor(cr.height) });
        // 尺寸变化后保持中心聚焦
        if (fgRef.current) {
          fgRef.current.centerAt(0, 0, 200);
        }
      }
    });
    ro.observe(containerRef.current);
    const onWinResize = () => measure();
    window.addEventListener('resize', onWinResize);
    return () => ro.disconnect();
  }, []);

  const nodeRelSize = 4;

  // 悬停高亮逻辑
  const handleNodeHover = node => {
    if (node) {
      const neighbors = new Set();
      const linkSet = new Set();
      
      data.links.forEach(link => {
        if (link.source.id === node.id || link.source === node.id) {
          neighbors.add(link.target.id || link.target);
          linkSet.add(link.id);
        }
        if (link.target.id === node.id || link.target === node.id) {
          neighbors.add(link.source.id || link.source);
          linkSet.add(link.id);
        }
      });
      
      neighbors.add(node.id);
      setHighlightNodes(neighbors);
      setHighlightLinks(linkSet);
    } else {
      setHighlightNodes(new Set());
      setHighlightLinks(new Set());
    }
    setHoveredNode(node);
  };

  const nodeCanvasObject = (node, ctx, globalScale) => {
    const label = node.label || node.id;
    const fontSize = 12 / globalScale + 2;
    const radius = node.type === 'Person' ? 6 : 4;
    
    // 判断是否高亮
    const isHighlight = hoveredNode ? highlightNodes.has(node.id) : true;
    const opacity = isHighlight ? 1 : 0.15;
    
    // 节点圆
    ctx.save();
    ctx.globalAlpha = opacity;
    ctx.beginPath();
    ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI, false);
    ctx.fillStyle = getNodeColor(node.type);
    ctx.fill();
    ctx.restore();
    
    // 标签显示逻辑：根据缩放级别和节点类型
    const shouldShowLabel = (() => {
      // 如果有悬停，只显示高亮节点的标签
      if (hoveredNode) return isHighlight;
      
      // 根据缩放级别显示标签
      if (globalScale > 2.5) return true; // 大缩放：显示所有
      if (globalScale > 1.5) return node.type === 'Person' || node.type === 'Skill'; // 中等：Person + Skill
      return node.type === 'Person'; // 小缩放：仅 Person
    })();
    
    if (shouldShowLabel) {
      const text = (node.type === 'Person' || node.type === 'Skill') ? label : node.type;
      // 默认标签透明度更低，悬停时才完全不透明
      const labelOpacity = hoveredNode ? opacity : Math.min(opacity * 0.6, 0.6);
      ctx.save();
      ctx.globalAlpha = labelOpacity;
      ctx.font = `${fontSize}px Sans-Serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      ctx.fillStyle = '#333';
      ctx.fillText(text, node.x, node.y + radius + 2);
      ctx.restore();
    }
  };

  const linkColor = link => {
    const isHighlight = hoveredNode ? highlightLinks.has(link.id) : true;
    return isHighlight ? '#999' : 'rgba(153, 153, 153, 0.15)';
  };
  
  const linkWidth = link => {
    const isHighlight = hoveredNode ? highlightLinks.has(link.id) : false;
    return isHighlight ? 2 : 1;
  };

  const onLinkClick = link => {
    setInfo(`关系: ${link.type} | From: ${link.source} -> ${link.target}`);
  };

  return (
    <Card
      title="简历图谱"
      extra={
        <Space>
          <Button onClick={load}>刷新</Button>
          <Popconfirm
            title="确认清空所有图数据？"
            okText="清空"
            okType="danger"
            cancelText="取消"
            onConfirm={handleClear}
          >
            <Button danger>清空</Button>
          </Popconfirm>
        </Space>
      }
    >
      <div style={{ marginBottom: 8 }}>
        <Typography.Text type={data.links.length ? 'secondary' : 'danger'}>
          {info || `节点数: ${data.nodes.length} | 关系数: ${data.links.length}`}
        </Typography.Text>
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: 50 }}>
          <Spin size="large" />
        </div>
      ) : data.nodes.length ? (
        <div ref={containerRef} style={{ width: '100%', height: typeof height === 'number' ? `${height}px` : height, minHeight: 360, border: '1px solid #d9d9d9', borderRadius: 4, overflow: 'hidden' }}>
          <ForceGraph2D
            ref={fgRef}
            graphData={data}
            width={dims.width || (containerRef.current ? Math.floor(containerRef.current.clientWidth) : 800)}
            height={dims.height || fallbackHeight}
            nodeId="id"
            linkDirectionalArrowLength={4}
            linkDirectionalArrowRelPos={1}
            linkDirectionalParticles={0}
            linkColor={linkColor}
            linkWidth={linkWidth}
            nodeCanvasObject={nodeCanvasObject}
            onNodeHover={handleNodeHover}
            nodePointerAreaPaint={(node, color, ctx) => {
              const radius = node.type === 'Person' ? 6 : 4;
              ctx.fillStyle = color;
              ctx.beginPath();
              ctx.arc(node.x, node.y, radius + 6, 0, 2 * Math.PI, false);
              ctx.fill();
            }}
            nodeRelSize={nodeRelSize}
            nodeVal={node => (node.type === 'Person' ? 6 : 3)}
            d3ForceInit={d3Force => {
              // 适中的斥力，避免节点过于分散
              d3Force.d3Force('charge').strength(-80).distanceMax(300);
              // 缩短链接距离，增强连接强度，让节点更紧凑
              d3Force.d3Force('link').distance(50).strength(0.5);
              // 减小碰撞半径，允许节点更靠近
              if (!d3Force.d3Force('collision')) {
                d3Force.d3Force('collision', d3Force.d3.forceCollide().radius(12));
              }
              // 添加中心引力，让孤立节点不会飘太远
              d3Force.d3Force('center', d3Force.d3.forceCenter(0, 0).strength(0.05));
            }}
            onLinkClick={onLinkClick}
            cooldownTicks={120}
            onEngineStop={() => {
              if (fgRef.current) {
                fgRef.current.centerAt(0, 0, 300);
                fgRef.current.zoom(1.5, 300);
              }
            }}
            d3VelocityDecay={0.35}
            d3Force='charge'
            onNodeClick={node => {
              setInfo(`节点: ${node.type} | ${node.label}`);
              setSelectedNode(node);
            }}
          />
          {/* 图内节点详情面板 */}
          {selectedNode && (
            <div
              style={{
                position: 'absolute',
                right: 24,
                top: '50%',
                transform: 'translateY(-50%)',
                width: 280,
                maxHeight: 320,
                overflow: 'auto',
                background: 'rgba(255,255,255,0.96)',
                borderRadius: 4,
                border: '1px solid #d9d9d9',
                padding: 14,
                boxShadow: '0 6px 16px rgba(0,0,0,0.18)'
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <Typography.Text strong>{`节点详情`}</Typography.Text>
                <Button size="small" type="link" onClick={() => setSelectedNode(null)}>
                  关闭
                </Button>
              </div>
              <Typography.Paragraph style={{ marginBottom: 6 }}>
                <Typography.Text type="secondary">类型：</Typography.Text>
                <Typography.Text>{selectedNode.type}</Typography.Text>
              </Typography.Paragraph>

              {selectedNode.type === 'Person' && (
                <div style={{ marginTop: 4 }}>
                  <Typography.Paragraph style={{ marginBottom: 4, fontSize: 12 }}>
                    <Typography.Text type="secondary">姓名：</Typography.Text>
                    <Typography.Text>{selectedNode.properties?.name || '简历未填写'}</Typography.Text>
                  </Typography.Paragraph>
                  <Typography.Paragraph style={{ marginBottom: 4, fontSize: 12 }}>
                    <Typography.Text type="secondary">邮箱：</Typography.Text>
                    <Typography.Text>{formatContact(selectedNode.properties?.email)}</Typography.Text>
                  </Typography.Paragraph>
                  <Typography.Paragraph style={{ marginBottom: 4, fontSize: 12 }}>
                    <Typography.Text type="secondary">电话：</Typography.Text>
                    <Typography.Text>{formatContact(selectedNode.properties?.phone)}</Typography.Text>
                  </Typography.Paragraph>
                </div>
              )}

              {(selectedNode.type === 'Education' || selectedNode.type === 'Project' || selectedNode.type === 'WorkExperience') && (
                <div style={{ marginTop: 4 }}>
                  {Object.keys(selectedNode.properties || {}).length === 0 && (
                    <Typography.Text type="secondary">暂无详细信息</Typography.Text>
                  )}
                  {Object.entries(selectedNode.properties || {}).map(([key, value]) => (
                    <Typography.Paragraph key={key} style={{ marginBottom: 4, fontSize: 12 }}>
                      <Typography.Text type="secondary">{key}：</Typography.Text>
                      <Typography.Text>{Array.isArray(value) ? value.join(', ') : String(value)}</Typography.Text>
                    </Typography.Paragraph>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      ) : (
        <Empty description="暂无图谱数据" />
      )}
    </Card>
  );
};

function getNodeLabel(node) {
  if (node.type === 'Person') {
    const name = node.properties?.name;
    if (name && String(name).trim().length > 0) return String(name);
    const email = node.properties?.email;
    if (email && String(email).includes('@')) return String(email).split('@')[0];
    const phone = node.properties?.phone;
    if (phone && String(phone).length >= 4) return `用户-${String(phone).slice(-4)}`;
    return 'Person';
  }
  return (
    node.properties?.name ||
    node.properties?.university ||
    node.properties?.company ||
    node.properties?.major ||
    node.type
  );
}

function getNodeColor(type) {
  const colorMap = {
    Person: '#5B8FF9',
    Education: '#5AD8A6',
    WorkExperience: '#5D7092',
    Skill: '#F6BD16',
    Project: '#E8684A'
  };
  return colorMap[type] || '#CCC';
}

function formatContact(value) {
  if (!value) {
    return '简历未填写';
  }
  const text = String(value).trim();
  return text.length ? text : '简历未填写';
}

export default Graph2D;


