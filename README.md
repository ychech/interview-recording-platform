# 🎙️ Voice Subtitle App

语音转文字 + 实时字幕 — 上传音频，通过阿里 DashScope ASR 识别，播放时字幕实时同步高亮。

## 快速开始

### 1. 安装依赖

```bash
cd backend
pip install -r requirements.txt
```

### 2. 配置 API Key

```bash
export DASHSCOPE_API_KEY="your-api-key"
```

### 3. 启动

```bash
cd backend
python app.py
```

打开浏览器访问 `http://localhost:8000`。

## 使用

1. 上传音频文件（WAV/MP3/M4A/FLAC，最大 50MB）
2. 等待 ASR 识别完成（1-3 秒）
3. 点击播放 — 字幕随音频实时高亮
4. 点击历史字幕行可跳转到对应位置

## ASR 模型

使用 **fun-asr-flash-8k-realtime**，支持中英双语，8kHz/16kHz 采样率。
