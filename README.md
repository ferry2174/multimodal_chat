# 禹和

---------------------

## 安装

使用anaconda管理环境：

```shell
conda create -n multimodal_chat python=3.11
cd ${multimodal_chat_dir}/yu-he
pip install -e .
```

## 开发注意事项

### 内部包引用 - mark with `gradio demo` will delete soon

主代码在notebook中，发布时，使用main.py作为主文件，引用notebook中的代码。为了让这种形式在visual studio开发，和发布后均可正确引入内部包，在所有内部包引用时都使用“from multimodal_chat.xx import yy”的形式，例如：

```python
from multimodal_chat.utils import md5
```

下面两种形式都不能在所有环境下正确运行：

```python
from utils import md5    # 在安装后不能正确运行
from .utils import md5   # 在开发环境不能正确运行
```

### python使用3.11

aotu-gptq包现在pypi里没有针对3.12版本的发布包，要安装比较麻烦。

### opencv-python 依赖系统库未安装

```shell
ImportError: libGL.so.1: cannot open shared object file: No such file or directory
```

那么需要安装依赖库：

```shell
apt-get update
apt-get install -y libgl1-mesa-dev
```

### gradio video组件受ssrf保护 `gradio demo`

gradio使用了safehttpx库访问http格式的video流，导致在本地测试时无法访问本地服务。
所以修改了下面文件的代码，暂时在本地可以调试视频。
/home/zhangjingbo/.conda/envs/multimodal_chat/lib/python3.11/site-packages/gradio/processing_utils.py
第294行：

```python
PUBLIC_HOSTNAME_WHITELIST = ["hf.co", "huggingface.co", "127.0.0.1", "localhost"]
```

### 目前使用的云服务不是安全链接 `wisemodel`

所以要设置浏览器，允许访问云服务，步骤如下：
1. 在地址栏输入`chrome://flags`并按回车。
2. 在搜索栏中输入`insecure`。
3. 找到`Insecure origins treated as secure`选项，将其设置为`Enabled`，并在输入框中添加您的网址（例如 `http://282hxrv5ozil.wisemodel-oswopgjr.wisemodel.cn:31916`）。
    注意：网址随着云端服务启动会变。
4. 重启浏览器。

### 在云环境里为python虚拟环境安装一个ipykernel `wisemodel`

因为wisemodel的开发环境除了/root/workspace目录以外，其他位置的文件在重启后都会消失，因此需要在其下安装一个虚拟环境

```shell
conda create --prefix /root/workspace/multimodal_chat python=3.11
conda activate /root/workspace/multimodal_chat
conda install ipykernel
python -m ipykernel install --user --name multimodal_chat --display-name "Python (multimodal_chat)"
```

### 在fastapi上配置安全访问

1. 安装mkcert

```shell
sudo apt update
sudo apt install libnss3-tools
sudo apt install mkcert
```

2. 安装根证书

```shell
mkcert -install
```

3. 生成证书

```shell
mkcert 192.168.1.5 127.0.0.1 localhost
```

4. 应用证书

```python
uvicorn.run(
    .., .., .., .., 
    ssl_keyfile=os.path.join(get_root_path(), "assets", "cert", ".."),
    ssl_certfile=os.path.join(get_root_path(), "assets", "cert", ".."),
)
```
