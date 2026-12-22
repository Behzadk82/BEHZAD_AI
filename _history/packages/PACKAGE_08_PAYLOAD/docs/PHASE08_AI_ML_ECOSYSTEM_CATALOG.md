# PACKAGE 08 — AI/ML Ecosystem (deep integrated scope)

Scope: roadmap items 74–95 plus the full user-provided ecosystem inventory (18 categories).

## Important installation policy

This package catalogs every named component and provides runtime-aware installation profiles. It does NOT claim that every framework is installed or executable on Android/Termux. Many components require Linux, NVIDIA GPU/CUDA, native libraries, external services, cloud credentials, model weights, or separate infrastructure. Termux receives the compatible core and catalog only; optional profiles are separate and must be installed on a compatible host.

## Category inventory

### 01 Infrastructure Environment
Python (3.8–3.10), Conda, Miniconda, Anaconda, Git, VS Code, PyCharm, Jupyter Notebook, JupyterLab, NVIDIA CUDA Toolkit, cuDNN, NVIDIA GPU Driver

### 02 Data Processing Numeric
NumPy, pandas, SciPy, Polars, DuckDB, PySpark, Dask, cuDF (RAPIDS), NetworkX, Zarr, Apache Arrow

### 03 Classical Machine Learning
scikit-learn, XGBoost, LightGBM, CatBoost, H2O, Vowpal Wabbit, River, RAPIDS cuML, MLlib

### 04 Deep Learning Frameworks
PyTorch, TensorFlow, Keras, JAX, Flax, dm-haiku, Equinox, PaddlePaddle, tinygrad, PyTorch Lightning

### 05 Optimization Acceleration
Triton, ONNX, ONNX Runtime, OpenVINO, TensorRT, oneDNN, GGML, DeepSpeed, Megatron-LM, Ray Tune, Optuna, Hyperopt

### 06 Nlp
Hugging Face Transformers, spaCy, NLTK, sentence-transformers, tokenizers, fairseq2, LibreTranslate, Stanza

### 07 Computer Vision
OpenCV, scikit-image, Kornia, Albumentations, timm, Ultralytics (YOLO), Detectron2, MMDetection, Segment Anything (SAM), Mask2Former, PaddleOCR, Tesseract, EasyOCR, MediaPipe, InsightFace, DeepFace, MMAction2, ByteTrack

### 08 Specialized Domains
Gymnasium, Stable-Baselines3, OpenRLHF, RecBole, TensorFlow Recommenders, NVIDIA Merlin, Surprise, LightFM, Implicit, Darts, sktime, GluonTS, Prophet, NeuralForecast, StatsForecast, tsai, Kats, PyTorch Forecasting, Merlion, TimesFM, PyOD, Alibi Detect, Anomalib, ADTK, PyTorch Geometric, DGL, cuGraph

### 09 Automl Optimization
AutoGluon, auto-sklearn, FLAML, TPOT, AutoKeras, NNI, PyCaret, H2O AutoML, BOHB

### 10 Agents Rag
LangChain, LangGraph, LlamaIndex, CrewAI, AutoGen, OpenHands, PydanticAI, browser-use, Mem0, RAGFlow, Cognita, Langroid, ScrapeGraphAI, Model Context Protocol (MCP)

### 11 Vector Databases
FAISS, Qdrant, Weaviate, Milvus, Chroma, Pinecone, pgvector, LanceDB, Deep Lake

### 12 Mlops Llmops
MLflow, Weights & Biases, DVC, Oxen, Kubeflow Pipelines, Apache Airflow, Flyte, Prefect, Dagster, FastAPI, vLLM, KServe, Triton Inference Server, BentoML, TorchServe, TensorFlow Serving, OpenLLM, Text Generation Inference (TGI), Evidently, WhyLabs, Arize

### 13 Edge Ai
llama.cpp, Ollama, ExecuTorch, LiteRT (TFLite), ONNX Runtime, MLC LLM, TinyChatEngine, Edge Impulse, microTVM

### 14 Visualization Interpretability
Matplotlib, Seaborn, Plotly, Bokeh, Altair, Streamlit, Gradio, Panel, SHAP, LIME, omni-eda, Datashader

### 15 Statistics Probability
Statsmodels, PyMC, ArviZ, Pyro, NumPyro, Stan, Edward2

### 16 Evaluation Safety Compliance
TorchMetrics, Evaluate (Hugging Face), MMLU, HumanEval, SWE-bench, Guidance, Guardrails AI, NeMo Guardrails, Langtrace, EU AI Act, NIST AI RMF, ISO 42001

### 17 Cloud Platforms
AWS SageMaker, Google Vertex AI, Azure Machine Learning, Databricks, Modal, Replicate

### 18 Generative Ai
Diffusers, ComfyUI, Stable Diffusion WebUI, FLUX.1, Dify

## Operational status semantics

- `cataloged_not_claimed_installed`: included in the audited inventory only.
- `optional_profile_install`: install only on a compatible runtime using the matching profile.
- `infrastructure_required`: GPU/native/server infrastructure must be provisioned first.
- `credentials_and_network_required`: external account/service and credentials required.
- `catalog_only`: standards, laws, or benchmark suites; not a Python package.
- Termux compatibility is explicitly not validated by catalog presence.

## Profiles

- `termux_core`: no bulk pip installation; preserve existing Termux project and SQLite.
- `linux_cpu`: common scientific and classical ML base.
- `linux_nlp`: NLP libraries.
- `linux_vision`: computer vision libraries.
- `linux_cuda`: GPU profile; vendor-matched framework builds only.
- `mlops_server`: API, tracking, monitoring and orchestration base.

## Model lifecycle / finance-specific controls

- Chronological holdout and expanding-window validation; no shuffled split for market time series.
- Explicit feature preprocessing; training-only fit of imputers/scalers; no hidden missing-value fabrication.
- Record dataset hash, feature names, parameters, random seed, code version and environment.
- Store model/evaluation artifacts through existing central SQLite service; no new parallel database.
- Separate unit-test success from real-market, out-of-sample, drift and production acceptance.
- SHAP/Optuna are lazy optional integrations; absence is reported rather than silently bypassed.

## Deferred acceptance

Live market data, source provenance, model quality, regime stability, GPU deployment, cloud integrations, monitoring and operational serving remain Awaiting_source or Awaiting_infrastructure until actually connected and tested.
