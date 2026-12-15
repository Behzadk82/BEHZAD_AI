"""Optional PyTorch architectures for tabular, sequence and temporal inputs."""
from __future__ import annotations


def build_torch_model(kind: str, *, input_size: int, output_size: int = 1,
                      hidden_size: int = 64, num_layers: int = 2, dropout: float = 0.1,
                      channels: int = 16, latent_size: int = 16, heads: int = 4):
    """Return an untrained torch.nn.Module. Training and persistence are intentionally separate."""
    import torch
    from torch import nn
    if min(input_size, output_size, hidden_size, num_layers, channels, latent_size, heads) < 1:
        raise ValueError("model dimensions must be positive")
    if kind == "mlp":
        return nn.Sequential(nn.Linear(input_size, hidden_size), nn.GELU(), nn.Dropout(dropout),
                             *sum(([nn.Linear(hidden_size, hidden_size), nn.GELU(), nn.Dropout(dropout)] for _ in range(num_layers-1)), []),
                             nn.Linear(hidden_size, output_size))
    if kind == "cnn1d":
        return nn.Sequential(nn.Conv1d(input_size, channels, 3, padding=1), nn.GELU(),
                             nn.Conv1d(channels, channels*2, 3, padding=1), nn.GELU(),
                             nn.AdaptiveAvgPool1d(1), nn.Flatten(), nn.Linear(channels*2, output_size))
    if kind in {"lstm", "gru"}:
        rnn = nn.LSTM if kind == "lstm" else nn.GRU
        class SequenceModel(nn.Module):
            def __init__(self):
                super().__init__(); self.rnn = rnn(input_size, hidden_size, num_layers=num_layers,
                    batch_first=True, dropout=dropout if num_layers > 1 else 0.0)
                self.head = nn.Linear(hidden_size, output_size)
            def forward(self, x):
                y, _ = self.rnn(x); return self.head(y[:, -1, :])
        return SequenceModel()
    if kind == "transformer":
        if hidden_size % heads:
            raise ValueError("hidden_size must be divisible by heads")
        class TemporalTransformer(nn.Module):
            def __init__(self):
                super().__init__(); self.project = nn.Linear(input_size, hidden_size)
                layer = nn.TransformerEncoderLayer(d_model=hidden_size, nhead=heads,
                    dim_feedforward=hidden_size*4, dropout=dropout, batch_first=True, norm_first=True)
                self.encoder = nn.TransformerEncoder(layer, num_layers=num_layers)
                self.head = nn.Linear(hidden_size, output_size)
            def forward(self, x):
                z = self.encoder(self.project(x)); return self.head(z[:, -1, :])
        return TemporalTransformer()
    if kind == "tft":
        if hidden_size % heads:
            raise ValueError("hidden_size must be divisible by heads")
        class GatedResidualNetwork(nn.Module):
            def __init__(self, width):
                super().__init__(); self.fc1=nn.Linear(width,width); self.fc2=nn.Linear(width,width)
                self.gate=nn.Linear(width,width); self.norm=nn.LayerNorm(width)
            def forward(self, z):
                h=torch.nn.functional.elu(self.fc1(z)); h=self.fc2(h)
                return self.norm(z + torch.sigmoid(self.gate(h))*h)
        class TemporalFusionTransformer(nn.Module):
            """TFT-style encoder for observed continuous covariates; no static/category embeddings."""
            def __init__(self):
                super().__init__(); self.variable_projectors=nn.ModuleList([nn.Linear(1,hidden_size) for _ in range(input_size)])
                self.variable_weights=nn.Sequential(nn.Linear(input_size*hidden_size,hidden_size),nn.ELU(),nn.Linear(hidden_size,input_size))
                self.variable_grn=GatedResidualNetwork(hidden_size)
                self.local_lstm=nn.LSTM(hidden_size,hidden_size,batch_first=True)
                self.post_lstm_gate=nn.Linear(hidden_size,hidden_size)
                self.post_lstm_norm=nn.LayerNorm(hidden_size)
                self.attention=nn.MultiheadAttention(hidden_size,heads,dropout=dropout,batch_first=True)
                self.post_attention_grn=GatedResidualNetwork(hidden_size)
                self.head=nn.Linear(hidden_size,output_size)
            def forward(self,x):
                variables=[proj(x[...,i:i+1]) for i,proj in enumerate(self.variable_projectors)]
                stacked=torch.stack(variables,dim=-2)
                weights=torch.softmax(self.variable_weights(torch.cat(variables,dim=-1)),dim=-1).unsqueeze(-1)
                selected=(stacked*weights).sum(dim=-2)
                selected=self.variable_grn(selected)
                local,_=self.local_lstm(selected)
                gated=self.post_lstm_norm(selected + torch.sigmoid(self.post_lstm_gate(local))*local)
                attended,_=self.attention(gated,gated,gated,need_weights=False)
                fused=self.post_attention_grn(gated+attended)
                return self.head(fused[:,-1,:])
        return TemporalFusionTransformer()
    if kind == "autoencoder":
        class AutoEncoder(nn.Module):
            def __init__(self):
                super().__init__(); self.encoder = nn.Sequential(nn.Linear(input_size, hidden_size), nn.GELU(), nn.Linear(hidden_size, latent_size))
                self.decoder = nn.Sequential(nn.Linear(latent_size, hidden_size), nn.GELU(), nn.Linear(hidden_size, input_size))
            def forward(self, x): return self.decoder(self.encoder(x))
            def encode(self, x): return self.encoder(x)
        return AutoEncoder()
    if kind == "vae":
        class VAE(nn.Module):
            def __init__(self):
                super().__init__(); self.hidden = nn.Linear(input_size, hidden_size)
                self.mu = nn.Linear(hidden_size, latent_size); self.logvar = nn.Linear(hidden_size, latent_size)
                self.decoder = nn.Sequential(nn.Linear(latent_size, hidden_size), nn.GELU(), nn.Linear(hidden_size, input_size))
            def forward(self, x):
                h = torch.nn.functional.gelu(self.hidden(x)); mu, logvar = self.mu(h), self.logvar(h)
                std = torch.exp(0.5 * logvar); z = mu + torch.randn_like(std) * std
                return {"reconstruction": self.decoder(z), "mu": mu, "logvar": logvar}
        return VAE()
    raise ValueError(f"unknown torch architecture: {kind}")
