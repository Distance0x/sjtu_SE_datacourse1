import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom'
import { Layout, Menu } from 'antd'
import { 
  HomeOutlined, 
  SearchOutlined,
  NodeIndexOutlined,
  ApartmentOutlined
} from '@ant-design/icons'
import Home from './pages/Home'
import GraphPage from './pages/GraphPage'
import QueryPage from './pages/QueryPage'
import './App.css'

const { Header, Content, Footer } = Layout

function App() {
  const menuItems = [
    {
      key: 'home',
      icon: <HomeOutlined />,
      label: <Link to="/">首页</Link>,
    },
    {
      key: 'graph',
      icon: <ApartmentOutlined />,
      label: <Link to="/graph">知识图谱</Link>,
    },
    {
      key: 'query',
      icon: <SearchOutlined />,
      label: <Link to="/query">候选人查询</Link>,
    },
  ]

  return (
    <Router>
      <Layout style={{ minHeight: '100vh' }}>
        <Header style={{ display: 'flex', alignItems: 'center' }}>
          <div style={{ color: 'white', fontSize: '20px', marginRight: '50px' }}>
            <NodeIndexOutlined /> 简历知识图谱系统
          </div>
          <Menu
            theme="dark"
            mode="horizontal"
            defaultSelectedKeys={['home']}
            items={menuItems}
            style={{ flex: 1, minWidth: 0 }}
          />
        </Header>
        
        <Content style={{ padding: '0 50px' }}>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/graph" element={<GraphPage />} />
            <Route path="/query" element={<QueryPage />} />
          </Routes>
        </Content>
      </Layout>
    </Router>
  )
}

export default App
