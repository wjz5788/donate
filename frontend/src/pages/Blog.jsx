import React from "react";
import { FileText } from "lucide-react";

export default function Blog() {
  return (
    <div className="min-h-[calc(100vh-64px)] flex flex-col items-center justify-center px-4">
      <div className="text-center max-w-2xl">
        <div className="w-20 h-20 mx-auto rounded-2xl bg-[#F6F9FC] flex items-center justify-center mb-6">
          <FileText className="w-10 h-10 text-[#635BFF]" />
        </div>
        <h1 className="text-4xl font-bold text-[#0A2540] mb-4">
          博客
        </h1>
        <p className="text-lg text-[#425466]">
          即将上线，敬请期待...
        </p>
      </div>
    </div>
  );
}
