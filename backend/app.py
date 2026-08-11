"""语音转文字 + 实时字幕后端服务"""
import os
import uuid
from pathlib import Path
from http import HTTPStatus

from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import dashscope
from dashscope.audio.asr import Recognition

# ---------- 配置 ----------
# 1. 先尝试读取 .env 文件
ENV_FILE = Path(__file__).parent / ".env"
if ENV_FILE.exists():
    with open(ENV_FILE) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

# 2. 再从系统环境变量读取
API_KEY = os.getenv("DASHSCOPE_API_KEY", "")

UPLOAD_DIR = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = FastAPI(title="Voice Subtitle App")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """返回前端页面"""
    return FileResponse(str(Path(__file__).parent.parent / "frontend" / "index.html"))


@app.get("/api/check-key")
async def check_key(api_key: str = ""):
    """检查 API Key 是否已配置（环境变量或前端传入）"""
    key = api_key or API_KEY
    if not key:
        return {"configured": False, "message": "请设置 API Key"}
    # 不真正验证，只检查是否提供了 key
    return {"configured": True, "message": "API Key 已配置"}


@app.post("/api/transcribe")
async def transcribe(file: UploadFile = File(...), api_key: str = Form("")):
    """
    上传音频文件，调用阿里 DashScope ASR 进行语音识别。
    api_key 可由前端传入（优先），或从环境变量/.env 读取。
    """
    # --- 确定 API Key ---
    key = api_key or API_KEY
    if not key:
        raise HTTPException(status_code=400, detail="请先设置 API Key（在页面上方输入框填写）")
    dashscope.api_key = key

    # --- 验证文件 ---
    if not file.filename:
        raise HTTPException(status_code=400, detail="请选择文件")

    # --- 保存文件 ---
    ext = Path(file.filename).suffix or ".wav"
    file_id = f"{uuid.uuid4().hex}{ext}"
    file_path = UPLOAD_DIR / file_id

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="文件为空")

    file_path.write_bytes(content)
    file_size_mb = len(content) / 1024 / 1024
    duration_estimate = file_size_mb / (16000 * 2 / 1024 / 1024) if ext == ".wav" else file_size_mb * 4

    # --- 调用 ASR ---
    try:
        recognition = Recognition(
            model='fun-asr-flash-8k-realtime',
            format='wav' if ext == '.wav' else ext.lstrip('.'),
            sample_rate=16000,
            callback=None,
        )
        result = recognition.call(str(file_path))

        if result.status_code != HTTPStatus.OK:
            raise HTTPException(status_code=500, detail=f"ASR 错误: {result.message}")

        # --- 解析结果 ---
        full_text = result.get_sentence()
        sentences = []

        output = result.output
        if output is None:
            output = {}

        raw_sentences = None
        if isinstance(output, dict):
            raw_sentences = output.get("sentences") or output.get("sentence")
        if isinstance(output, list):
            raw_sentences = output

        if raw_sentences and isinstance(raw_sentences, list):
            for s in raw_sentences:
                if isinstance(s, dict):
                    sentences.append({
                        "begin_time": s.get("begin_time", 0),
                        "end_time": s.get("end_time", 0),
                        "text": s.get("text", "").strip(),
                    })
        else:
            dur = float(duration_estimate) if duration_estimate > 0 else 10.0
            sentences.append({
                "begin_time": 0,
                "end_time": int(dur * 1000),
                "text": full_text or "（未识别到语音）",
            })

        return JSONResponse({
            "success": True,
            "file_id": file_id,
            "full_text": full_text,
            "sentences": sentences,
            "request_id": recognition.get_last_request_id(),
            "first_package_delay_ms": recognition.get_first_package_delay(),
            "last_package_delay_ms": recognition.get_last_package_delay(),
        })

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")


@app.get("/api/audio/{file_id}")
async def get_audio(file_id: str):
    """提供音频文件用于前端播放"""
    file_path = UPLOAD_DIR / file_id
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(str(file_path), media_type="audio/wav")


# 静态文件挂载放最后，避免覆盖路由
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent.parent / "frontend")), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
