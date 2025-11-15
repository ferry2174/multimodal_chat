class YuheApp {
    constructor() {
        // Global Variables
        this.chatId = null;
        this.currentSpeaker = null; 
        this.audioContext;
        this.isChatActive = false;
        this.audioWorkletNode;
        this.sampleRate;
        this.audioBuffer = [];
        this.silenceTimer;
        this.lastSubtitle = "";
        this.isUserSpeakFinish = false;
        this.host = '';
    }

    // Fetch user media (camera)
    async setupUserVideo() {
        try {
            const constraints = {
                video: true,
                audio: {
                    echoCancellation: true,
                }
            };
            const stream = await navigator.mediaDevices.getUserMedia(constraints);
            const videoElement = document.getElementById('userVideo');
            videoElement.srcObject = stream;
            await videoElement.play();
            console.log(`video with and height: ${videoElement.videoWidth} x ${videoElement.videoHeight}`);
            // Setup audio recorder
            this.setupAudioWorklet(stream);
            // Start sending video frames 
            this.startSendingVideoFrames(stream);
            // 多媒体开启后，开始交互流程
            this.interactionFlow(); 
            document.getElementById('startButton').style.display = 'none'; 
        } catch (error) {
            console.error('Error accessing user camera or microphone:', error);
        }
    }

    async setupAudioWorklet(stream) {
        const audioContext = new (window.AudioContext || window.webkitAudioContext)();
        try {
            await audioContext.audioWorklet.addModule('/static/streaming_asr_processor.js');
            this.sampleRate = audioContext.sampleRate;
        
            this.audioWorkletNode = new AudioWorkletNode(audioContext, 'streaming-asr-processor');
            const source = audioContext.createMediaStreamSource(stream);
            source.connect(this.audioWorkletNode);

            this.audioWorkletNode.port.onmessage = (event) => this.handleProcessorMessage(
                event, this.chatId, this.currentSpeaker, this.isUserSpeakFinish, this.audioBuffer, this.sampleRate
            );
        
        } catch (error) { 
            console.error('Error loading Audio Worklet Module:', error); 
        }
    }

    async handleProcessorMessage(event, chatId, currentSpeaker, isUserSpeakFinish, audioBuffer, sampleRate) {
        const { type, data } = event.data;
        if (type === 'audioData' && currentSpeaker === 'user' || isUserSpeakFinish) {
            const audioData = Array.from(data);   // 第1个声道
            Array.prototype.push.apply(this.audioBuffer, audioData);
            if (this.audioBuffer.length * 1000 / sampleRate < 600) {
                return true;
            }
            if (this.audioBuffer.length === 0) {
                console.error('audioBuffer is empty. Skipping send.');
                return false;
            }

            const dtype = Number.isInteger(this.audioBuffer[0]) ? 'int32' : 'float32';

            const requestData = {
                id: chatId,
                sample_rate: sampleRate,
                audio: Array.from(this.audioBuffer),
                is_final: isUserSpeakFinish,
                dtype: dtype,
            };
            this.audioBuffer.length = 0;
            if (isUserSpeakFinish) isUserSpeakFinish = false;
            const text = await this.sendAudioStreaming(requestData);
            this.displaySubtitle(text);
        } else {
            this.audioBuffer.length = 0;
        }
    }

    async sendAudioStreaming(data) {
        const response = await fetch(`${this.host}/api/v1/audio/asr_streaming`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data),
        });
        const result = await response.json();
        return result.data.text;
    }

    // Start sending video frames 
    startSendingVideoFrames(stream) { 
        const canvas = document.createElement('canvas'); 
        const ctx = canvas.getContext('2d'); 
        const sendFrame = async () => {
            if (this.isChatActive) { 
                try { 
                    // 创建一个临时 canvas 元素，用于将图像转换为 ImageData 
                    const videoElement = document.getElementById('userVideo');
                    canvas.width = videoElement.videoWidth; 
                    canvas.height = videoElement.videoHeight; 
                    // 将捕获的图像绘制到 canvas 上 
                    ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height); 
                    // 将 canvas 内容转换为 base64 编码的字符串 
                    const dataUrl = canvas.toDataURL('image/jpeg');
                    const base64String = dataUrl.split(',')[1]; // 获取 base64 部分
                    // 发送视频帧数据 
                    await this.sendVideoFrame(this.chatId, base64String, canvas.width, canvas.height); 
                } catch (error) { 
                    console.error('Error capturing frame:', error); 
                }
            } 
            requestAnimationFrame(sendFrame); 
        } 
        requestAnimationFrame(sendFrame); 
    }

    async sendVideoFrame(id, base64Image, width, height) {
        const timestamp = Date.now() / 1000; // 获取当前时间戳（秒）

        // 创建请求数据
        const requestData = {
            id: id,
            frame: base64Image,
            width: width,
            height: height
        };

        const response = await fetch(`${this.host}/api/v1/video/save_frame`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestData),
        });
        const responseData = await response.json();
        if (responseData.code !== 0) {
            console.error('Error sending video frame:', responseData.message);
        }
        return responseData;
    }


    // API Calls
    async startChat(chatMeta) {
        const response = await fetch(`${this.host}/api/v1/start_chat/${chatMeta}`);
        const data = await response.json();
        this.chatId = data.data.id;
        this.isChatActive = true;
        return this.chatId;
    }

    async startStep() {
        const response = await fetch(`${this.host}/api/v1/start_step/${this.chatId}`);
        const data = await response.json();
        return data.data;
    }

    async endStep() {
        const response = await fetch(`${this.host}/api/v1/end_step/${this.chatId}`);
        const data = await response.json();
        return data.data;
    }

    async endChat() {
        this.isChatActive = false;
        await fetch(`${this.host}/api/v1/end_chat/${this.chatId}`);
    }

    // Interaction Logic
    async interactionFlow() {
        this.chatId = await this.startChat('default_meta');

        while (true) {
            const state = await this.startStep();
            if (state.type == 'face_rec') {
                this.updateStatusIndicator();

                let faceDetected = false; 
                this.faceDetectedTimer = null; 
                // 使用标志位避免多余的检测逻辑
                let isDetectionActive = true; 
                const faceDetectionInterval = setInterval(async () => { 
                    // 只有在检测未结束时处理人脸框
                    const faceData = await this.detectFace(); 
                    if (isDetectionActive) {
                        await this.handleFaceDetection(faceData); 
                    }
                    if (faceData.code === 0) { 
                        if (!this.faceDetectedTimer) { 
                            this.faceDetectedTimer = setTimeout(() => { 
                                faceDetected = true; 
                            }, 3000); // 人脸出现3秒后设置为true 
                        } 
                    } else { 
                        clearTimeout(this.faceDetectedTimer); 
                        this.faceDetectedTimer = null; 
                    } 
                }, 200); 
                await new Promise((resolve) => { 
                    const checkFaceDetected = setInterval(() => { 
                        if (faceDetected) { 
                            // 停止所有检测逻辑
                            isDetectionActive = false; 
                            clearInterval(faceDetectionInterval); 
                            clearInterval(checkFaceDetected); 
                            resolve(); 
                        } 
                    }, 200); // 每0.5秒检查一次 
                });
                // 人脸识别阶段结束，清除 Canvas
                const canvas = document.getElementById('faceCanvas');
                const context = canvas.getContext('2d');
                context.clearRect(0, 0, canvas.width, canvas.height);
            } else if (state.type == 'speech') {
                this.currentSpeaker = state.speaker;
                this.updateStatusIndicator(this.currentSpeaker);
                if (this.currentSpeaker === 'assistant') {
                    this.displaySubtitle(state.video_subtitle);
                    const audioStreamUrl = `${this.host}/api/v1/audio/play_streaming/${state.audio}`;
                    await this.waitForAudioToFinish(audioStreamUrl);
                } else if (this.currentSpeaker === 'user') {
                    // Wait for user to finish speaking
                    this.isUserSpeakFinish = false;
                    this.resetSilenceTimer();
                    await new Promise((resolve) => {
                        const checkUserSpeaking = setInterval(() => {
                            // 如果字幕停止更新3秒，则认为用户停止说话
                            const subtitle = document.getElementById('subtitle').textContent;
                            if (subtitle !== this.lastSubtitle) {
                                this.resetSilenceTimer();
                                this.lastSubtitle = subtitle;
                            } else {
                                this.checkForSilence();
                            }
                            if (this.isUserSpeakFinish) {
                                clearInterval(checkUserSpeaking);
                                this.isUserSpeakFinish = false;
                                resolve();
                            }
                        }, 500); // Check every 500ms
                    });
                }
            } else {
                console.error('Unknown state type:', state.type);
                throw new Error('Unknown state type', state.type);
            }
            const endState = await this.endStep();
            if (endState.stage !== 'finished') {
                this.clearSubtitle()
            } else {
                break;
            }
        }
        this.audioWorkletNode.port.postMessage({
            isChatActive: this.isChatActive
        });
        this.audioWorkletNode.disconnect();
        await this.endChat();
    }
    async detectFace() { 
        const response = await fetch(`${this.host}/api/v1/video/face_detection/${this.chatId}`); 
        const faceData = await response.json(); 
        return faceData; 
    } 
    async handleFaceDetection(faceData) { 
        const videoElement = document.getElementById('userVideo');
        const canvas = document.getElementById('faceCanvas');
        const context = canvas.getContext('2d');
        context.clearRect(0, 0, canvas.width, canvas.height);
        if (faceData.code === 0) { 
            // 人脸范围
            this.clearSubtitle();
            const [x1, y1, x2, y2] = faceData.data.face_pos;
            // 获取视频容器和视频实际显示区域信息
            const containerElement = document.querySelector('.video-container');
            const containerRect = containerElement.getBoundingClientRect();
            const videoAspectRatio = videoElement.videoWidth / videoElement.videoHeight;
            const containerAspectRatio = containerRect.width / containerRect.height;
            let videoWidth, videoHeight, videoLeft, videoTop;
            if (videoAspectRatio > containerAspectRatio) {
                // 视频宽度撑满容器
                videoWidth = containerRect.width;
                videoHeight = videoWidth / videoAspectRatio;
                videoLeft = containerRect.left;
                videoTop = containerRect.top + (containerRect.height - videoHeight) / 2;
            } else {
                // 视频高度撑满容器
                videoHeight = containerRect.height;
                videoWidth = videoHeight * videoAspectRatio;
                videoTop = containerRect.top;
                videoLeft = containerRect.left + (containerRect.width - videoWidth) / 2;
            }
            // 设置 Canvas 尺寸与视频显示区域一致
            canvas.style.left = `${videoLeft}px`; 
            canvas.style.top = `${videoTop}px`; 
            canvas.style.width = `${videoWidth}px`; 
            canvas.style.height = `${videoHeight}px`; 
            canvas.width = videoWidth;
            canvas.height = videoHeight;
            // 将人脸检测的坐标按视频显示区域缩放
            const scale = videoWidth / videoElement.videoWidth;
            const scaledX1 = x1 * scale;
            const scaledY1 = y1 * scale;
            const scaledX2 = x2 * scale;
            const scaledY2 = y2 * scale;
            // 绘制人脸框
            context.strokeStyle = 'green';
            context.lineWidth = 2;
            context.strokeRect(scaledX1, scaledY1, scaledX2 - scaledX1, scaledY2 - scaledY1);

            // 人脸关键点位
            const kp = faceData.data.keypoints;
            // 设置绘图样式
            context.fillStyle = 'red';       // 点的颜色
            for (let i = 0; i < kp.length; i += 2) {
                const pointX = kp[i] * scale;
                const pointY = kp[i + 1] * scale;
                // 绘制圆形点
                context.beginPath();
                context.arc(pointX, pointY, 3, 0, 2 * Math.PI);
                context.fill();
                // 可选：绘制点的标签（例如点的索引）
                context.font = `${10 * scale}px Arial`;
                context.fillText(`(${i / 2 + 1})`, pointX + 5, pointY);
            }
        } else if (faceData.code === 3) { 
            this.clearSubtitle(); 
            this.displaySubtitle('请将您的脸移入摄像头范围'); 
        } else if (faceData.code === 4) { 
            this.clearSubtitle(); 
            this.displaySubtitle('摄像头范围只能出现您的脸'); 
        } 
    }
    resetSilenceTimer() {
        if (this.silenceTimer) clearTimeout(this.silenceTimer);

        this.silenceTimer = setTimeout(() => {
            if (this.currentSpeaker === 'user') {
                this.isUserSpeakFinish = true;
            }
        }, 3000); // Stop listening after 3 seconds of silence
    }
    checkForSilence() {
        if (!this.silenceTimer) {
            this.resetSilenceTimer();
        }
    }

    // Helper Functions
    updateStatusIndicator(speaker) {
        const indicator = document.querySelector('.status-indicator');
        if (speaker === 'user') {
            indicator.className = 'status-indicator green';
        } else {
            indicator.className = 'status-indicator red';
        } 
    }

    displaySubtitle(text) {
        const subtitleElement = document.getElementById('subtitle');
        subtitleElement.textContent += text;
    }

    clearSubtitle() {
        const subtitleElement = document.getElementById('subtitle');
        subtitleElement.textContent = '';
    }

    async playAudio(audioUrl) {
        const audio = new Audio(audioUrl);
        await audio.play();
        return new Promise((resolve) => {
            audio.onended = resolve;
        });
    }

    async waitForAudioToFinish(audioUrl) {
        //await this.playAudio(audioUrl);
        try {
            await this.playAudioStreamWithWorklet(audioUrl);
        } catch (error) {
            console.error('Error while playing audio:', error); 
        }
    }
    async playAudioStreamWithWorklet(audioStreamUrl) {
        const audioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 48000 });
        try {
            // 注册 AudioWorkletProcessor
            await audioContext.audioWorklet.addModule('/static/streaming_play_processor.js');
            // 创建 AudioWorkletNode
            const audioWorkletNode = new AudioWorkletNode(audioContext, 'streaming-play-processor');
            // 连接到音频输出
            audioWorkletNode.connect(audioContext.destination);
            // Fetch 音频流
            const response = await fetch(audioStreamUrl);
            if (!response.ok) {
                throw new Error(`Failed to fetch audio stream: ${response.statusText}`);
            }
            const reader = response.body.getReader();
            // 读取流并发送到 AudioWorklet
            let decoderBuffer = new Uint8Array(); // 存储拼接的音频数据
            while (true) {
                const { done, value } = await reader.read();
                if (done) {
                    console.log('Audio stream ended.');
//                        audioWorkletNode.port.postMessage({ command: 'end' }); // 通知工作线程流结束
                    break;
                }
                // 拼接当前接收到的音频数据
                decoderBuffer = new Uint8Array([...decoderBuffer, ...value]);
            }
            const audioBuffer = await audioContext.decodeAudioData(decoderBuffer.buffer);
            const float32Array = audioBuffer.getChannelData(0);
            // 将流数据发送到 AudioWorkletProcessor
            audioWorkletNode.port.postMessage({ command: 'process', chunk: float32Array });
            // 用一个 Promise 来控制音频播放完成后主线程的继续执行
            const audioFinished = new Promise((resolve) => {
                // 监听 AudioWorkletNode 的结束事件
                audioWorkletNode.port.onmessage = (event) => {
                    if (event.data.status === 'ended') {
                        console.log('Playback finished, cleaning up...');
                        audioContext.close();
                        resolve();  // 音频播放结束，主线程继续
                    }
                };
            });
            await audioFinished;
        } catch (error) {
            console.error('Error while streaming audio:', error);
            audioContext.close();
        }
    }


    init() { 
        document.getElementById('startButton').addEventListener('click', () => { 
            this.setupUserVideo(); 
        }); 
    };
}

