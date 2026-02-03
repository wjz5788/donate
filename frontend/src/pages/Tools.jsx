import React, { useState } from "react";
import {
  ScanLine,
  X,
  AlertTriangle,
  CheckCircle2,
  Image,
  Shield,
  Sparkles,
} from "lucide-react";

// Utility
const cx = (...arr) => arr.filter(Boolean).join(" ");

// API Helper
async function jsonFetch(url, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  const r = await fetch(url, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const msg = data?.detail || data?.message || data?.error || `HTTP ${r.status}`;
    throw new Error(msg);
  }
  return data;
}

async function uploadFetch(url, formData) {
  const r = await fetch(url, {
    method: "POST",
    body: formData,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const msg = data?.detail || data?.message || data?.error || `HTTP ${r.status}`;
    throw new Error(msg);
  }
  return data;
}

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

function Card({ children, className, glow = false }) {
  return (
    <div
      className={cx(
        "relative rounded-xl border border-[#E6EBF1] bg-white overflow-hidden",
        glow && "shadow-[0_2px_8px_rgba(0,0,0,0.08)]",
        className
      )}
    >
      {glow && (
        <div className="absolute inset-0 bg-gradient-to-br from-[#635BFF]/[0.02] via-transparent to-transparent pointer-events-none" />
      )}
      <div className="relative">{children}</div>
    </div>
  );
}

function Button({
  children,
  variant = "primary",
  size = "md",
  disabled = false,
  loading = false,
  className,
  ...props
}) {
  const variants = {
    primary:
      "bg-gradient-to-r from-[#667eea] to-[#764ba2] text-white hover:opacity-90 shadow-[0_1px_2px_rgba(0,0,0,0.1)]",
    secondary:
      "bg-white text-[#0A2540] hover:bg-[#F6F9FC] border border-[#E6EBF1]",
    ghost: "text-[#425466] hover:text-[#0A2540] hover:bg-[#F6F9FC]",
    danger:
      "bg-[#FF5252] text-white hover:bg-[#E04848] shadow-[0_1px_2px_rgba(0,0,0,0.1)]",
  };

  const sizes = {
    sm: "px-3 py-1.5 text-sm",
    md: "px-4 py-2 text-sm",
    lg: "px-6 py-3 text-base",
  };

  return (
    <button
      disabled={disabled || loading}
      className={cx(
        "inline-flex items-center justify-center gap-2 font-medium rounded-lg transition-all duration-200",
        "disabled:opacity-50 disabled:cursor-not-allowed",
        "active:scale-[0.98]",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {loading && (
        <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
      )}
      {children}
    </button>
  );
}

// Result Display
function ResultCard({ result }) {
  if (!result) {
    return (
      <Card className="p-6 flex flex-col items-center justify-center text-center">
        <div className="w-16 h-16 rounded-2xl bg-[#F6F9FC] flex items-center justify-center mb-4">
          <ScanLine className="w-8 h-8 text-[#A3ACB9]" />
        </div>
        <h3 className="text-lg font-medium text-[#0A2540] mb-2">准备就绪</h3>
        <p className="text-sm text-[#425466] max-w-xs">
          填写内容并上传图片，系统将自动分析并返回审核结果
        </p>
      </Card>
    );
  }

  const isPass = result.decision === "PASS";

  return (
    <Card
      glow
      className={cx(
        "p-6",
        isPass ? "border-[#00D4AA]/30" : "border-[#FF5252]/30"
      )}
    >
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <div
            className={cx(
              "w-12 h-12 rounded-xl flex items-center justify-center",
              isPass
                ? "bg-[#00D4AA]/10 border border-[#00D4AA]/20"
                : "bg-[#FF5252]/10 border border-[#FF5252]/20"
            )}
          >
            {isPass ? (
              <CheckCircle2 className="w-6 h-6 text-[#00A884]" />
            ) : (
              <AlertTriangle className="w-6 h-6 text-[#FF5252]" />
            )}
          </div>
          <div>
            <h3 className="text-lg font-bold text-[#0A2540]">
              {isPass ? "审核通过" : "审核未通过"}
            </h3>
            <p className="text-sm text-[#425466]">
              {result.message || (isPass ? "内容符合规范" : "检测到敏感内容")}
            </p>
          </div>
        </div>
        <Badge tone={isPass ? "success" : "error"}>{isPass ? "PASS" : "NO"}</Badge>
      </div>

      {isPass && result.code && (
        <div className="mb-6 p-4 bg-[#00D4AA]/5 border border-[#00D4AA]/10 rounded-xl">
          <p className="text-xs text-[#425466] mb-1">放行码</p>
          <p className="text-2xl font-mono font-bold text-[#00A884] tracking-wider">
            {result.code}
          </p>
        </div>
      )}

      {!isPass && result.error_parts && result.error_parts.length > 0 && (
        <div className="mb-6">
          <p className="text-xs text-[#425466] mb-3 uppercase tracking-wider">问题部分</p>
          <div className="space-y-2">
            {result.error_parts.map((part, i) => {
              const partNameMap = {
                title: "标题",
                description: "说明",
                tags: "标签",
                subtitles: "字幕",
                image: "图片"
              };
              return (
                <div
                  key={i}
                  className="flex items-center gap-3 p-3 bg-[#FF5252]/5 border border-[#FF5252]/10 rounded-xl"
                >
                  <AlertTriangle className="w-4 h-4 text-[#FF5252] flex-shrink-0" />
                  <span className="text-sm text-[#0A2540]">{partNameMap[part] || part}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {!isPass && result.hits && result.hits.length > 0 && (
        <div className="mb-6">
          <p className="text-xs text-[#425466] mb-3 uppercase tracking-wider">命中项</p>
          <div className="space-y-2">
            {result.hits.map((hit, i) => (
              <div
                key={i}
                className="flex items-center gap-3 p-3 bg-[#FF5252]/5 border border-[#FF5252]/10 rounded-xl"
              >
                <AlertTriangle className="w-4 h-4 text-[#FF5252] flex-shrink-0" />
                <span className="text-sm text-[#0A2540]">{hit.word || hit}</span>
                {hit.level && (
                  <Badge tone={hit.level === "red" ? "error" : "warning"} className="ml-auto">
                    {hit.level}
                  </Badge>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {result.snippets && result.snippets.length > 0 && (
        <div>
          <p className="text-xs text-[#425466] mb-3 uppercase tracking-wider">上下文</p>
          <div className="space-y-2">
            {result.snippets.map((s, i) => (
              <div key={i} className="p-3 bg-[#F6F9FC] rounded-xl">
                <div className="flex items-center gap-2 mb-2">
                  <Badge tone={s.level === "red" ? "error" : "warning"}>{s.level}</Badge>
                  <span className="text-xs text-[#425466]">{s.word}</span>
                </div>
                <p className="text-sm text-[#0A2540] font-mono">{s.snippet}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}

// Upload Form Section
function UploadFormSection({ onResult }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [subtitle, setSubtitle] = useState("");
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile) {
      if (selectedFile.size > 2 * 1024 * 1024) {
        setErr("图片文件大小不能超过 2MB");
        return;
      }
      if (!selectedFile.type.match(/image\/(jpeg|png|jpg)/i)) {
        setErr("只支持 JPG、PNG 格式的图片");
        return;
      }
      setFile(selectedFile);
      setErr("");
      const reader = new FileReader();
      reader.onloadend = () => setPreview(reader.result);
      reader.readAsDataURL(selectedFile);
    }
  };

  const clearFile = () => {
    setFile(null);
    setPreview(null);
  };

  const formatFileSize = (bytes) => {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
    return (bytes / (1024 * 1024)).toFixed(1) + " MB";
  };

  const submit = async () => {
    if (!title.trim()) {
      setErr("请输入标题");
      return;
    }

    setBusy(true);
    setErr("");

    try {
      let textResult = null;
      let imageResult = null;

      // 使用详细审核接口检查文本内容
      textResult = await jsonFetch("/review_detailed", {
        method: "POST",
        body: {
          title: title.trim(),
          description: description.trim(),
          tags: "",
          subtitles: subtitle.trim()
        },
      });

      if (file) {
        const formData = new FormData();
        formData.append("file", file);
        imageResult = await uploadFetch("/review_image", formData);
      }

      // 构建最终结果
      const finalResult = {
        decision: textResult.result === "OK" ? "PASS" : "NO",
        code: textResult.code || null,
        hits: [],
        snippets: [],
        error_parts: textResult.error_parts || [],
        message: textResult.message || ""
      };

      // 如果有图片结果，合并
      if (imageResult) {
        if (imageResult.decision === "NO") {
          finalResult.decision = "NO";
          if (!finalResult.error_parts.includes("image")) {
            finalResult.error_parts.push("image");
          }
        }
        if (imageResult.hits) {
          finalResult.hits.push(...imageResult.hits);
        }
        if (imageResult.snippets) {
          finalResult.snippets.push(...imageResult.snippets);
        }
        if (imageResult.code && !finalResult.code) {
          finalResult.code = imageResult.code;
        }
      }

      onResult(finalResult);
    } catch (e) {
      setErr(String(e?.message || e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="p-6">
      <div className="text-center mb-6">
        <h2 className="text-2xl font-bold text-[#0A2540] mb-2">Slice Guard</h2>
        <p className="text-sm text-[#425466]">测试上传页面 - 跳过登录步骤</p>
      </div>

      <div className="space-y-5">
        <div>
          <label className="block text-sm font-medium text-[#0A2540] mb-2">
            标题 <span className="text-[#FF5252]">*</span>
          </label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="请输入标题"
            className="w-full px-4 py-3 bg-white border border-[#E6EBF1] rounded-xl text-[#0A2540] placeholder:text-[#A3ACB9] focus:outline-none focus:ring-2 focus:ring-[#635BFF]/20 focus:border-[#635BFF] transition-all"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-[#0A2540] mb-2">
            说明
          </label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="请输入说明"
            rows={3}
            className="w-full px-4 py-3 bg-white border border-[#E6EBF1] rounded-xl text-[#0A2540] placeholder:text-[#A3ACB9] resize-none focus:outline-none focus:ring-2 focus:ring-[#635BFF]/20 focus:border-[#635BFF] transition-all"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-[#0A2540] mb-2">
            字幕
          </label>
          <textarea
            value={subtitle}
            onChange={(e) => setSubtitle(e.target.value)}
            placeholder="请输入字幕内容"
            rows={4}
            className="w-full px-4 py-3 bg-white border border-[#E6EBF1] rounded-xl text-[#0A2540] placeholder:text-[#A3ACB9] resize-none focus:outline-none focus:ring-2 focus:ring-[#635BFF]/20 focus:border-[#635BFF] transition-all"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-[#0A2540] mb-2">
            图片文件 <span className="text-[#425466] font-normal">(最大 2MB, JPG/PNG)</span>
          </label>
          
          {!file ? (
            <div className="border-2 border-dashed border-[#E6EBF1] rounded-xl p-6 text-center hover:border-[#635BFF]/50 hover:bg-[#635BFF]/5 transition-all">
              <input
                type="file"
                accept="image/jpeg,image/png,image/jpg"
                onChange={handleFileChange}
                className="hidden"
                id="image-upload"
              />
              <label htmlFor="image-upload" className="cursor-pointer block">
                <div className="flex items-center justify-center gap-2 text-[#0A2540]">
                  <Image className="w-4 h-4" />
                  <span className="text-sm font-medium">点击选择图片</span>
                </div>
              </label>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="flex items-center justify-between text-sm text-[#425466]">
                <span>已选择: {file.name} ({formatFileSize(file.size)})</span>
                <button
                  onClick={clearFile}
                  className="text-[#FF5252] hover:text-[#E04848] transition-colors"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              {preview && (
                <div className="relative w-32 h-32 rounded-xl overflow-hidden border border-[#E6EBF1]">
                  <img
                    src={preview}
                    alt="Preview"
                    className="w-full h-full object-cover"
                  />
                </div>
              )}
            </div>
          )}
        </div>

        {err && (
          <div className="flex items-center gap-2 p-3 bg-[#FF5252]/10 border border-[#FF5252]/20 rounded-xl">
            <AlertTriangle className="w-4 h-4 text-[#FF5252] flex-shrink-0" />
            <p className="text-sm text-[#FF5252]">{err}</p>
          </div>
        )}

        <Button
          onClick={submit}
          loading={busy}
          className="w-full py-4 text-base font-medium"
        >
          <ScanLine className="w-5 h-5" />
          提交检测
        </Button>
      </div>
    </Card>
  );
}

// Main Tools Page
export default function Tools() {
  const [result, setResult] = useState(null);

  return (
    <div className="max-w-2xl mx-auto px-4 sm:px-6 py-8">
      <div className="space-y-6">
        <UploadFormSection onResult={setResult} />
        <ResultCard result={result} />
      </div>
    </div>
  );
}
