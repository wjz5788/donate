import React from "react";
import { Link } from "react-router-dom";
import { Shield, FileText, Wrench } from "lucide-react";

export default function Home() {
  return (
    <div className="min-h-[calc(100vh-64px)] flex flex-col items-center justify-center px-4">
      <div className="text-center max-w-2xl">
        <div className="w-20 h-20 mx-auto rounded-2xl bg-gradient-to-r from-[#667eea] to-[#764ba2] flex items-center justify-center mb-6">
          <Shield className="w-10 h-10 text-white" />
        </div>
        <h1 className="text-4xl font-bold text-[#0A2540] mb-4">
          Slice Guard
        </h1>
        <p className="text-lg text-[#425466] mb-8">
          内容审核系统 - 保护您的内容安全
        </p>
        <div className="flex flex-wrap justify-center gap-4">
          <Link
            to="/tools"
            className="inline-flex items-center gap-2 px-6 py-3 bg-gradient-to-r from-[#667eea] to-[#764ba2] text-white rounded-xl font-medium hover:opacity-90 transition-opacity"
          >
            <Wrench className="w-5 h-5" />
            工具
          </Link>
          <Link
            to="/blog"
            className="inline-flex items-center gap-2 px-6 py-3 bg-white text-[#0A2540] border border-[#E6EBF1] rounded-xl font-medium hover:bg-[#F6F9FC] transition-colors"
          >
            <FileText className="w-5 h-5" />
            博客
          </Link>
        </div>
      </div>
    </div>
  );
}
