class StreamingAudioProcessor extends AudioWorkletProcessor {

    constructor() {
        super();
        this.isChatActive = true;
        this.port.onmessage = (event) => {
            if (event.data.isChatActive) {
                this.isChatActive = event.data.isChatActive;
            }
        };
      }

    process(inputs, outputs, parameters) {
        const input = inputs[0];
        if (input && input.length > 0) {
            const channelData = input[0];
            // 将音频数据传递到主线程（假设以 Float32Array 的形式传递）
            this.port.postMessage({
                type: 'audioData',
                data: channelData
            });
        }
        if (this.isChatActive) {
            return true; // 返回 true 保持 processor 运行
        } else {
            return false;
        }
    }
}

registerProcessor('streaming-asr-processor', StreamingAudioProcessor);