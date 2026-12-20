import gc
import threading
import os
from pathlib import Path

import numpy as np
import streamlit as st


LABELS = ('Anger', 'Fear', 'Happy', 'Love', 'Sadness')
NAMES = {'dapt_mtl': 'DAPT + MTL', 'kontrol': 'IndoBERT Baseline'}


@st.cache_resource(show_spinner = False)
def resources():
    return threading.Lock(), {}


def locate(arm):
    folder = os.getenv('MODEL_DIR')
    if folder:
        root = Path(folder)
        file = root / (arm + '.pt')
        if not file.is_file():
            file = root / (arm + '_1_128') / 'best.pt'
        return file, str(root / 'tokenizer')

    from huggingface_hub import hf_hub_download

    repo = os.getenv('HF_REPO_ID')
    token = os.getenv('HF_TOKEN')
    if not token or not repo:
        raise FileNotFoundError('Model access has not been configured.')

    def download(filename):
        return Path(hf_hub_download(
            repo_id = repo,
            filename = filename,
            revision = os.getenv('HF_REVISION', 'main'),
            token = token
        ))

    for name in ('config.json', 'vocab.txt', 'tokenizer_config.json', 'special_tokens_map.json'):
        tokenizer_dir = download('tokenizer/' + name).parent

    return download(arm + '.pt'), str(tokenizer_dir)


def load_model(arm):
    import torch
    from torch import nn
    from transformers import BertConfig, BertModel, BertTokenizerFast

    class EmotionModel(nn.Module):
        def __init__(self, encoder, drop, multitask):
            super().__init__()
            self.encoder = encoder
            width = encoder.config.hidden_size
            self.dropout = nn.Dropout(drop)
            self.head = nn.Linear(width, 5)
            self.sentiment = nn.Linear(width, 2) if multitask else None

        def forward(self, ids, mask):
            cls = self.encoder(input_ids = ids, attention_mask = mask).last_hidden_state[:, 0]
            shared = self.dropout(cls)
            auxiliary = self.sentiment(shared) if self.sentiment is not None else None

            return self.head(shared), auxiliary

    torch.set_num_threads(max(1, int(os.getenv('CPU_THREADS', '2'))))
    path, source = locate(arm)
    tokenizer = BertTokenizerFast.from_pretrained(source, local_files_only = True)
    config = BertConfig.from_pretrained(source, local_files_only = True)

    if (config.num_hidden_layers, config.hidden_size, config.vocab_size) != (24, 1024, 30522):
        raise ValueError('The encoder configuration does not match IndoBERT Large.')

    weights = torch.load(path, map_location = 'cpu', weights_only = True, mmap = True)

    with torch.device('meta'):
        model = EmotionModel(BertModel(config, add_pooling_layer = False), 0.35, arm == 'dapt_mtl')

    model.load_state_dict(weights, strict = True, assign = True)
    positions = torch.arange(config.max_position_embeddings).expand((1, -1))
    model.encoder.embeddings.position_ids = positions
    model.encoder.embeddings.token_type_ids = torch.zeros_like(positions)
    model.eval()

    return model, tokenizer


def predict(texts, arm, progress = None):
    if arm not in NAMES or not texts:
        raise ValueError('Select a model and enter at least one review.')

    lock, cache = resources()
    with lock:
        if arm not in cache:
            cache.clear()
            gc.collect()
            cache[arm] = load_model(arm)

        return classify(texts, *cache[arm], progress)


def classify(texts, model, tokenizer, progress):
    import torch

    order = sorted(range(len(texts)), key = lambda idx: len(texts[idx]))
    scores = np.empty((len(texts), 5))
    positive = np.empty(len(texts)) if model.sentiment is not None else None

    with torch.inference_mode():
        for start in range(0, len(texts), 4):
            ids = order[start:start + 4]
            tokens = tokenizer(
                [texts[i] for i in ids],
                padding = True,
                truncation = True,
                max_length = 192,
                return_tensors = 'pt'
            )

            emotion, sentiment = model(tokens.input_ids, tokens.attention_mask)
            scores[ids] = emotion.float().softmax(1).numpy()

            if positive is not None:
                positive[ids] = sentiment.float().softmax(1)[:, 1].numpy()

            if progress:
                progress((start + len(ids)) / len(texts))

    return scores, positive
