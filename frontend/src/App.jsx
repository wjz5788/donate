import React from "react";
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from "react-router-dom";
import { Shield, FileText, Wrench, Sparkles } from "lucide-react";
import Home from "./pages/Home";
import Blog from "./pages/Blog";
import Tools from "./pages/Tools";

// Utility
const cx = (...arr) => arr.filter(Boolean).join(" ");

// Components
function Badge({ children, tone = "neutral", className }) {
  const map = {
    neutral: "bg-[#F6F9FC] text-[#425466] border-[#E6EBF1]",
    info: "bg-[#635BFF]/10 text-[#635BFF] border-[#635BFF]/20",
    success: "bg-[#00D4AA]/10 text-[#00A884] border-[#00D4AA]/20",
    warning: "bg-[#FFB800]/10 text-[#B38600] border-[#FFB800]/20",
    error: "bg-[#FF5252]/10 text-[#FF5252] border-[#FF5252]/20",
    purple: "bg-[#635BFF]/10 text-[#635BFF] border-[#635BFF]/20",
  };
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 px-3 py-1 text-xs font-medium rounded-full border",
        map[tone],
        className
      )}
    >
      {children}
    </span>
  );
}

// Navigation Link
function NavLink({ to, children, icon: Icon }) {
  const location = useLocation();
  const isActive = location.pathname === to;

  return (
    <Link
      to={to}
      className={cx(
        "inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200",
        isActive
          ? "bg-[#635BFF]/10 text-[#635BFF]"
          : "text-[#425466] hover:text-[#0A2540] hover:bg-[#F6F9FC]"
      )}
    >
      {Icon && <Icon className="w-4 h-4" />}
      {children}
    </Link>
  );
}

// Header
function Header() {
  return (
    <header className="sticky top-0 z-40 border-b border-[#E6EBF1] bg-white/80 backdrop-blur-xl">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link to="/" className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-r from-[#667eea] to-[#764ba2] flex items-center justify-center">
              <Shield className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-sm font-bold text-[#0A2540] tracking-tight">Slice Guard</h1>
              <p className="text-[10px] text-[#425466] uppercase tracking-wider">内容审核系统</p>
            </div>
          </Link>
        </div>

        <nav className="hidden sm:flex items-center gap-1">
          <NavLink to="/" icon={Shield}>
            主页
          </NavLink>
          <NavLink to="/blog" icon={FileText}>
            博客
          </NavLink>
          <NavLink to="/tools" icon={Wrench}>
            工具
          </NavLink>
        </nav>

        <div className="flex items-center gap-4">
          <Badge tone="purple">
            <Sparkles className="w-3 h-3" />
            AI 驱动
          </Badge>
        </div>
      </div>

      {/* Mobile Navigation */}
      <div className="sm:hidden border-t border-[#E6EBF1] bg-white">
        <div className="max-w-6xl mx-auto px-4 py-2 flex items-center justify-around">
          <Link
            to="/"
            className="flex flex-col items-center gap-1 px-3 py-2 text-[#425466] hover:text-[#0A2540]"
          >
            <Shield className="w-5 h-5" />
            <span className="text-xs">主页</span>
          </Link>
          <Link
            to="/blog"
            className="flex flex-col items-center gap-1 px-3 py-2 text-[#425466] hover:text-[#0A2540]"
          >
            <FileText className="w-5 h-5" />
            <span className="text-xs">博客</span>
          </Link>
          <Link
            to="/tools"
            className="flex flex-col items-center gap-1 px-3 py-2 text-[#425466] hover:text-[#0A2540]"
          >
            <Wrench className="w-5 h-5" />
            <span className="text-xs">工具</span>
          </Link>
        </div>
      </div>
    </header>
  );
}

// Main App
function App() {
  return (
    <Router>
      <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 text-[#0A2540]">
        <Header />
        <main>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/blog" element={<Blog />} />
            <Route path="/tools" element={<Tools />} />
          </Routes>
        </main>
      </div>
    </Router>
  );
}

export default App;
