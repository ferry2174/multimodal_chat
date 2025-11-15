from setuptools import find_packages, setup

from utils.versions import get_version


install_requires = [
    "importnb>=2023.11.1",
    "gradio>=5.8.0",
    "soundfile>=0.12.1",
    "funasr>=1.1.16",
    "torch>=2.5.1",
    "torchaudio>=2.5.1",
    "torchvision>=0.20.1",
    "transformers>=4.47.0",
    "opencv-python>=4.10.0.84",
    "accelerate>=1.2.0",
    "optimum>=1.23.3",
    "auto-gptq>=0.7.1",
    "fastapi>=0.115.6",
    "uvicorn>=0.30.0",
    "onnx>=1.16.0",
    "onnxconverter_common>=1.14.0",
    "numpy>=1.26.4",
    "huggingface_hub>=0.33.5",
    "datasets>=3.0.0,<=3.0.1",     # modelscope Tasks.face_recognition
    "scikit-image>=0.25.0",        # modelscope Tasks.face_recognition
    "tqdm>=4.66.3",                # conflict with openxlab package, openxlab use tqdm~=4.65.0
    "requests>=2.32.2",            # conflict with openxlab package, openxlab use tqdm~=2.28.2
    "sentence_transformers>=3.3.0",
]

# 计算机视觉相关，暂时不用
temp_install_requires = ["qwen_vl_utils>=0.0.8", "torchvision>=0.20.1" "flash_attn>=2.7.2"]

extras = {}

# Typing extra dependencies list is duplicated in `.pre-commit-config.yaml`
# Please make sure to update the list there when adding a new typing dependency.
extras["typing"] = [
    "typing-extensions>=4.8.0",
    "types-PyYAML",
    "types-requests",
    "types-simplejson",
    "types-toml",
    "types-tqdm",
    "types-urllib3",
]

extras["quality"] = [
    "ruff>=0.5.0",
    "mypy==1.5.1",
    "libcst==1.4.0",
]

extras["doc"] = [
    "sphinx>=8.1.0",
    "sphinx-autobuild>=2024.10.3",
    "sphinx_rtd_theme>=3.0.0",
    "myst_parser>=4.0.0",
    "sphinx-markdown-tables>=0.0.17",
]

extras["dev"] = [
    "pipdeptree>=2.24.0",
    "torchsummary>=1.5.1"
]

extras["rag"] = [
    "pymilvus>=2.5.3",
    "milvus-model>=0.2.11",
    "onnxruntime>=1.20.1",
]

extras["langchain"] = [
    "langchain>=0.3.14",
    "langgraph>=0.2.63",
    "langsmith>=0.2.11",
]

extras["openai"] = [
    "openai>=1.59.7",
    "langchain-openai>=0.3.8",
    "langchain-deepseek>=0.1.2",
]

extras["all"] = extras["quality"] + extras["typing"] + extras["doc"] + extras["dev"]

entry_points = {
    "console_scripts": [
        "start_app=multimodal_chat:start_app",
        "stop_app=multimodal_chat:stop_app",
        "start_demo=multimodal_chat:start_demo",
        "stop_demo=multimodal_chat:stop_demo",
    ],
}

package_data = {
    "multimodal_chat.frontend": [
        "static/**/*",
        "templates/**/*",
    ],
    "multimodal_chat": [
        "assets/**/*",
    ]
}

exclude_package_data = {
    "": ["cosyvoice*", "matcha*"],
}


setup(
    name="multimodal_chat",
    version=get_version(),
    author="ZhangJingbo",
    author_email="4498237@qq.com",
    description="Yuhe, make communication more warm.",
    long_description=open("README.md", "r", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    keywords="communication video machine-learning models natural-language-processing deep-learning pytorch pretrained-models",
    license="",
    url="",
    package_dir={"": "src"},
    packages=find_packages(
        where="src",
        include=["multimodal_chat*", "multimodal_chat.backend*", "multimodal_chat.gradio_demo*", "multimodal_chat.frontend*"],
        exclude=["multimodal_chat.cosyvoice*", "multimodal_chat.matcha*"]
    ),
    include_package_data=True,
    package_data=package_data,
    exclude_package_data=exclude_package_data,
    extras_require=extras,
    python_requires=">=3.10.0",
    install_requires=install_requires,
    entry_points=entry_points,
    classifiers=[
        "Intended Audience :: Developers",
        "Intended Audience :: Education",
        "Intended Audience :: Science/Research",
        "License :: OSI Approved :: Apache Software License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3 :: Only",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
    ],
)
