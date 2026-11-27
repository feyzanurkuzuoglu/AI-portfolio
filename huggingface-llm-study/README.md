Hugging Face Transformers & LLM Study Notebooks
A collection of hands-on learning notebooks based on the Hugging Face LLM Course, covering transformer inference, fine-tuning, dataset processing, and semantic search.

The purpose of this repository is to document my practical learning in NLP and large language models as an AI engineering student. These notebooks contain course exercises, personal experiments, and troubleshooting notes rather than original research or production-ready applications.
Notebooks
Notebook	Topics
[Transformers pipelines](huggingface_transformers_0.ipynb)	Sentiment analysis, zero-shot classification, text generation, masked language modeling, named entity recognition, question answering, summarization, translation, image classification, and speech recognition
[Using Transformers](hf_llm_2-using_transformers.ipynb)	Pretrained models, tokenization, input IDs, logits, padding, truncation, attention masks, and batching
[Inference and deployment](hf_llm_2-deployment.ipynb)	vLLM experiments, sampling parameters, generation control, and GPU memory management
[Data preprocessing and fine-tuning](hf_llm_3-data_preprocessing.ipynb)	BERT on GLUE/MRPC, dynamic padding, Trainer API, custom PyTorch training and evaluation loops, Accelerate, and experiment tracking examples
[Model sharing](hf_llm_4-sharing.ipynb)	Hugging Face Hub authentication, repository management, and model publishing exercises
[Working with datasets](hf_llm_5-datasets.ipynb)	Loading local and remote data, filtering, mapping, batched tokenization, Pandas integration, dataset splits, serialization, and streaming
[Creating a custom dataset](hf_llm_5-creating_your_own_dataset.ipynb)	Collecting GitHub issues and comments through the GitHub API, cleaning data, and dataset publishing exercises
[Semantic search with FAISS](hf_llm_5-search_engine.ipynb)	Text embeddings using sentence-transformers/multi-qa-mpnet-base-dot-v1 and similarity search over a GitHub issues dataset


Tools and libraries
- Python and Jupyter Notebook
- PyTorch
- Hugging Face Transformers, Datasets, Hub, Evaluate, and Accelerate
- FAISS, NumPy, and Pandas
- Requests and tqdm
- vLLM and Weights & Biases (selected experiments)
Getting started
Clone or download this repository and open the notebooks in Jupyter or Google Colab.

For most exercises, a starting environment can be installed with:
python -m pip install jupyter torch transformers datasets huggingface_hub evaluate accelerate numpy pandas requests tqdm faiss-cpu
Some notebooks require additional packages, external datasets, or compatible GPU/CUDA environments. The vLLM notebook requires a separate compatible environment; follow the vLLM installation documentation. The FAISS notebook includes a GPU installation cell that can be skipped when using faiss-cpu, subject to adapting GPU-specific operations if needed.

Read each cell before running it. Hub publishing, repository deletion, and other authenticated operations should only be executed deliberately using your own account. Never commit access tokens.
Status and limitations
These are learning notebooks, not a fully reproducible software package. Some cells deliberately demonstrate errors; others contain incomplete experiments or environment-dependent failures, including CUDA/NCCL compatibility, unavailable dataset URLs, and interrupted runs. Package versions are not pinned, and the notebooks have not been independently verified end to end in a clean environment.
References and attribution
- Hugging Face LLM Course
- Transformers documentation
- Datasets documentation
- FAISS
Course-derived examples and explanatory material are attributed to the Hugging Face course and its contributors. Third-party models, datasets, and course materials remain subject to their respective licenses and usage conditions.
