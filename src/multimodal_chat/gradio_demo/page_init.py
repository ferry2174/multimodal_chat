js = """
function intialize() {
    // 同步视频和对话框高度
    function syncHeight() {
        // 产品页元素高度对齐
        const chatCam = document.getElementById('chat_cam');
        const chatBox = document.getElementById('chatbox');
        const camHeight = chatCam.offsetHeight;
        chatBox.style.height = camHeight + 'px';

        // 数据页元素高度对齐
        const dataDisplay = document.getElementById('data_display');
        const resultVideo = document.getElementById('result_video');
        const videoHeight = resultVideo.offsetHeight;
        dataDisplay.style.height = videoHeight + 'px';

        // 表格高度与视频对齐
        const pElement = document.querySelector('#data_display p');
        // 检查 <p> 元素内容是否为“结构化数据”
        if (pElement && pElement.textContent.trim() === '结构化数据') {
            const parentContainer = pElement.parentElement;
            // 将父容器的高度设置为 100%
            if (parentContainer) {
                parentContainer.style.height = '100%';
            }
            // 找到 <p> 元素的下一个兄弟元素
            const siblingDiv = pElement.nextElementSibling;
            // 如果下一个兄弟元素是 div，则设置其高度为 100%
            if (siblingDiv && siblingDiv.tagName.toLowerCase() === 'div') {
                siblingDiv.classList.add('sibling-container-fixed-height');
                parentContainer.style.display = 'flex';
                parentContainer.style.flexDirection = 'column';
            }
        }
    }
    // 如果chat_cam的高度可能会动态变化，监听调整
    window.addEventListener('resize', syncHeight);

    // 弹出直播画面，并隐藏操作按钮
    video = document.getElementById("chat_cam");
    var buttons = video.getElementsByTagName('button');
    for (var i = 0; i < buttons.length; i++) {
        if (buttons[i].textContent.includes('Click to Access Webcam')) {
            buttons[i].click();
            break;
        }
    }
    function hide_stream_button() {
        video = document.getElementById("chat_cam");
        var buttons = video.getElementsByTagName('button');
        for (var i = 0; i < buttons.length; i++) {
            if (buttons[i].getAttribute('aria-label') == 'capture photo') {
                buttons[i].parentElement.style.display = 'none';
                clearInterval(interval);
                break;
            }
        }
        // 初始同步对话框高度
        syncHeight();
    }
    let interval = setInterval(hide_stream_button, 100);

    // 删除对话框的队列信息展示
    // 获取目标元素
    const chatbox = document.getElementById('chatbox');
    // 定义需要监听的类名
    const blockedClasses = ['wrap', 'default', 'minimal', 'translucent'];
    // 创建一个MutationObserver实例
    const observer = new MutationObserver((mutationsList) => {
        for (const mutation of mutationsList) {
            if (mutation.type === 'childList') {
                // 检查新增的子节点
                mutation.addedNodes.forEach(node => {
                    if (node.nodeType === Node.ELEMENT_NODE) { // 确保是元素节点
                        const element = node;
                        // 检查元素的classList是否包含被阻止的类名
                        if (blockedClasses.some(cls => element.classList.contains(cls))) {
                            console.log(`阻止了插入的元素：`, element);
                            element.remove(); // 移除该元素
                        }
                    }
                });
            }
        }
    });
    // 配置MutationObserver监听选项
    const config = { childList: true, subtree: false };
    // 开始监听
    observer.observe(chatbox, config);

    // 删除对话框的省略号框
    // 创建 MutationObserver 实例
    const observer_1 = new MutationObserver((mutationsList) => {
        for (const mutation of mutationsList) {
            if (mutation.type === 'childList') {
                mutation.addedNodes.forEach(node => {
                    // 检查是否是元素节点
                    if (node.nodeType === Node.ELEMENT_NODE) {
                        const element = node;
                        // 如果直接插入的是 container 元素，立即删除
                        if (element.classList.contains('container')) {
                            console.log(`阻止了 container 元素插入：`, element);
                            element.remove();
                        }
                    }
                });
            }
        }
    });
    // 配置 MutationObserver 的监听选项
    const config_1 = { childList: true, subtree: true };
    // 启动监听 chatbox
    observer_1.observe(chatbox, config_1);
}
"""

css = """
    #data_display, #result_video {
        min-height: 500px !important;
    }
    .sibling-container-fixed-height {
        height: 100% !important;
    }
    th { text-align: center !important; }
"""
