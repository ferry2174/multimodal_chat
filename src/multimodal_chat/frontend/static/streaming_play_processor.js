class AudioStreamProcessor extends AudioWorkletProcessor {
    constructor() {
        super();
        this.audioBufferQueue = []; // 存储音频数据的队列
        this.isPlaying = true; // 控制是否继续播放
        this.bufferSize = 1024; // 每次处理的样本数，控制播放节奏

        // 监听主线程消息
        this.port.onmessage = (event) => {
            const { command, chunk } = event.data;
            if (command === 'process') {
                this.enqueueAudioData(chunk); // 处理音频数据
            } 
        };
    }

    // 将接收到的音频数据添加到队列
    enqueueAudioData(chunk) {
        if (!(chunk instanceof Float32Array)) {
            console.error('Received invalid chunk:', chunk);
            return;
        }
        // 将接收到的 chunk 放入队列
        this.audioBufferQueue.push(chunk);
    }

    // 每次调用时，从队列中输出音频数据
    process(inputs, outputs) {
        const output = outputs[0][0]; // 获取输出缓冲区（单声道）

        // 如果没有数据，就填充静音
        if (this.audioBufferQueue.length === 0) {
            output.fill(0);
        } else {
            const nextBuffer = this.audioBufferQueue.shift();

            // 如果队列中的缓冲区小于需要的输出大小，填充剩余部分
            if (nextBuffer.length < output.length) {
                output.set(nextBuffer);
                output.fill(0, nextBuffer.length); // 填充静音
            } else {
                output.set(nextBuffer.slice(0, output.length));
                // 如果缓冲区剩余数据还没处理完，放回队列中
                if (nextBuffer.length > output.length) {
                    this.audioBufferQueue.unshift(nextBuffer.slice(output.length));
                }
            }
            // 自动结束
            if (this.audioBufferQueue.length === 0) {
                this.isPlaying = false; // 播放结束
            }
        }
        // 如果播放结束，且没有数据在队列中，通知主线程
        if (!this.isPlaying && this.audioBufferQueue.length === 0) {
            this.port.postMessage({ status: 'ended' });
            return false; // 停止调用 process()
        }
        return true; // 保持处理活跃
    }
}
// 注册 AudioWorkletProcessor
registerProcessor('streaming-play-processor', AudioStreamProcessor);
