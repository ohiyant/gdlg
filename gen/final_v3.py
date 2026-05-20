import librosa
import numpy as np
import os,sys
import time
import sounddevice
from collections import Counter
 
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader, Subset

import pandas as pd
 
### CNN area
 
DATASET_CLASSES = [
    "accordion", "banjo", "cello", "clap", "clarinet", "cowbell", "dobro", "cymbal", "flute", "guitar_ac", "guitar_ba", 
    "guitar_el", "harmonica", "harmonium", "hat", "horn", "keyboard", "kick", "mandolin", "organ", "piano", "saxophone", "shakers",
    "tambourine", "tom", "trombone", "trumpet", "ukulele", "vibraphone", "violin"
]

 
# ── SE Block ───────────────────────────────────────────────────────────────────
class SEBlock(nn.Module):
    def __init__(self, channels, reduction=16):
        super().__init__()
        self.se = nn.Sequential(
            nn.AdaptiveAvgPool2d(1),
            nn.Flatten(),
            nn.Linear(channels, channels // reduction),
            nn.ReLU(),
            nn.Linear(channels // reduction, channels),
            nn.Sigmoid(),
        )
    def forward(self, x):
        scale = self.se(x).view(x.size(0), x.size(1), 1, 1)
        return x * scale
 
 
# ── Residual Block ─────────────────────────────────────────────────────────────
class ResBlock(nn.Module):
    def __init__(self, channels):
        super().__init__()
        self.block = nn.Sequential(
            nn.Conv2d(channels, channels, kernel_size=3, padding=1),
            nn.BatchNorm2d(channels),
            nn.ReLU(),
            nn.Conv2d(channels, channels, kernel_size=3, padding=1),
            nn.BatchNorm2d(channels),
        )
        self.se   = SEBlock(channels)
        self.relu = nn.ReLU()
 
    def forward(self, x):
        return self.relu(self.se(self.block(x)) + x)
 
 
# ── SpecAugment ────────────────────────────────────────────────────────────────
def spec_augment(mel, freq_mask_param=20, time_mask_param=20, num_masks=2):
    """Randomly mask frequency bands and time steps on a mel tensor (C, F, T)."""
    mel = mel.clone()
    _, n_mels, n_frames = mel.shape
    for _ in range(num_masks):
        f  = np.random.randint(0, freq_mask_param)
        f0 = np.random.randint(0, max(1, n_mels - f))
        mel[:, f0:f0 + f, :] = 0
        t  = np.random.randint(0, time_mask_param)
        t0 = np.random.randint(0, max(1, n_frames - t))
        mel[:, :, t0:t0 + t] = 0
    return mel
 
 
# ── Main Model ─────────────────────────────────────────────────────────────────
class AudioCNN(nn.Module):
    def __init__(self, n_classes: int, n_mels: int = 128):
        super().__init__()
        self.features = nn.Sequential(
            # Block 1 — 1→32
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Dropout2d(0.15),
 
            # Block 2 — 32→64
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Dropout2d(0.15),
 
            # Residual blocks at 64 channels
            ResBlock(64),
            ResBlock(64),
 
            # Block 3 — 64→128
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.BatchNorm2d(128),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Dropout2d(0.25),
 
            # Block 4 — 128→256 + SE
            nn.Conv2d(128, 256, kernel_size=3, padding=1),
            nn.BatchNorm2d(256),
            nn.ReLU(),
            SEBlock(256),
 
            nn.AdaptiveAvgPool2d(1),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(256, 512),
            nn.ReLU(),
            nn.Dropout(0.6),             # increased from 0.5
            nn.Linear(512, 256),
            nn.ReLU(),
            nn.Dropout(0.4),             # extra layer to slow memorization
            nn.Linear(256, n_classes),
        )
 
    def forward(self, x):
        return self.classifier(self.features(x))
 
 
# ── Dataset ────────────────────────────────────────────────────────────────────
class AudioDataset(Dataset):
    def __init__(self, data_dir, class_list, sr=22050, duration=1.0,
                 n_mels=128, hop_length=512, augment=False):
        self.sr, self.duration       = sr, duration
        self.n_mels, self.hop_length = n_mels, hop_length
        self.augment                 = augment
        self.class_to_idx            = {c: i for i, c in enumerate(class_list)}
        self.samples                 = []
 
        for cls in class_list:
            cls_dir = os.path.join(data_dir, cls)
            if not os.path.isdir(cls_dir):
                continue
            for fname in os.listdir(cls_dir):
                if fname.lower().endswith((".wav", ".mp3", ".ogg", ".flac")):
                    self.samples.append((os.path.join(cls_dir, fname),
                                         self.class_to_idx[cls]))
 
    def __len__(self): return len(self.samples)
 
    def __getitem__(self, idx):
        path, label = self.samples[idx]
        target_len  = int(self.sr * self.duration)
        y, _        = librosa.load(path, sr=self.sr, mono=True, duration=self.duration)
        if len(y) < target_len:
            y = np.pad(y, (0, target_len - len(y)))
        if self.augment:
            y = self._augment(y, target_len)

        # Channel 1 — mel
        mel    = librosa.feature.melspectrogram(y=y, sr=self.sr, n_mels=self.n_mels, hop_length=self.hop_length)
        mel_db = librosa.power_to_db(mel, ref=np.max)
        mel_db = (mel_db - mel_db.mean()) / (mel_db.std() + 1e-6)

        # Channel 2 — MFCC
        mfcc = librosa.feature.mfcc(y=y, sr=self.sr, n_mfcc=self.n_mels, hop_length=self.hop_length)
        mfcc = (mfcc - mfcc.mean()) / (mfcc.std() + 1e-6)

        # Channel 3 — spectral contrast
        contrast = librosa.feature.spectral_contrast(y=y, sr=self.sr, hop_length=self.hop_length)
        contrast = np.resize(contrast, (self.n_mels, contrast.shape[1]))
        contrast = (contrast - contrast.mean()) / (contrast.std() + 1e-6)

        # Align and stack
        n_frames = mel_db.shape[1]
        mfcc     = mfcc[:, :n_frames]
        contrast = contrast[:, :n_frames]

        tensor = torch.tensor(
            np.stack([mel_db, mfcc, contrast], axis=0),
            dtype=torch.float32
        )
        if self.augment:
            tensor = spec_augment(tensor)
        return tensor, label
 
    def _augment(self, y, target_len):
        y = y * np.random.uniform(0.7, 1.3)
        if np.random.rand() < 0.5:
            y = librosa.effects.time_stretch(y, rate=np.random.uniform(0.85, 1.15))
        if np.random.rand() < 0.1:
            y = librosa.effects.pitch_shift(y, sr=self.sr, n_steps=np.random.randint(-2, 3))
        if np.random.rand() < 0.3:
            y = y + np.random.randn(len(y)) * 0.005
        y = y[:target_len] if len(y) > target_len else np.pad(y, (0, target_len - len(y)))
        return y
 
 
# ── Training ───────────────────────────────────────────────────────────────────
def train_and_save(
    data_dir:    str   = "Dataset",
    output_path: str   = "ds_cnn.pt",
    epochs:      int   = 30,           # more epochs since we regularize harder
    batch_size:  int   = 32,
    lr:          float = 3e-4,
    val_split:   float = 0.15,
    resume:      bool  = True,

):

    # ── Dataset ────────────────────────────────────────────────────────────

    full_ds    = AudioDataset(data_dir, DATASET_CLASSES, duration=1.0, augment=True)
    val_ds_raw = AudioDataset(data_dir, DATASET_CLASSES, duration=1.0, augment=False)
 
    print(f"\nTotal samples found: {len(full_ds)}")
    if len(full_ds) == 0:
        raise RuntimeError(f"No audio files found in '{data_dir}'. Check your data_dir path.")
 
    label_counts = Counter(label for _, label in full_ds.samples)
    class_counts = [label_counts.get(i, 0) for i in range(len(DATASET_CLASSES))]
 
    print("\n[Dataset composition]")
    for cls, idx in full_ds.class_to_idx.items():
        print(f"  {cls:<15} {label_counts.get(idx, 0):>5} samples")
    print(f"  {'TOTAL':<15} {len(full_ds):>5}\n")
 
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Training on {device}  |  {len(DATASET_CLASSES)} classes")
 
    print("[Classes actually loaded:]")
    for cls in DATASET_CLASSES:
        cls_dir = os.path.join(data_dir, cls)
        exists  = os.path.isdir(cls_dir)
        count   = label_counts.get(full_ds.class_to_idx[cls], 0)
        print(f"  {cls:<15} dir_exists={exists}  samples={count}")
    print()
 
    indices = list(range(len(full_ds)))
    np.random.shuffle(indices) 

    val_n   = max(1, int(len(full_ds) * val_split))
    train_n = len(full_ds) - val_n

    print(f"[DEBUG] train: {train_n}  val: {val_n}")
 
    val_labels = [full_ds.samples[i][1] for i in indices[:val_n]]
    print(f"[DEBUG] val class distribution: {Counter(val_labels)}\n")
 
    train_ds = Subset(full_ds,    indices[val_n:])
    val_ds   = Subset(val_ds_raw, indices[:val_n])
 
    # WeightedRandomSampler to oversample rare classes
    sample_weights       = torch.tensor([1.0 / (class_counts[label] + 1)
                                         for _, label in full_ds.samples])
    train_sample_weights = sample_weights[indices[val_n:]]
    sampler = torch.utils.data.WeightedRandomSampler(
        weights=train_sample_weights,
        num_samples=len(train_sample_weights),
        replacement=True,
    )
 
    train_loader = DataLoader(train_ds, batch_size=batch_size, sampler=sampler,
                              num_workers=4, pin_memory=False)
    val_loader   = DataLoader(val_ds,   batch_size=batch_size, shuffle=False,
                              num_workers=4, pin_memory=False)
 
    # ── Model ──────────────────────────────────────────────────────────────
    model     = AudioCNN(n_classes=len(DATASET_CLASSES)).to(device)

    model = AudioCNN(n_classes=len(DATASET_CLASSES)).to(device)

    if resume and os.path.exists(output_path):
        print(f"[Resume] Loading weights from '{output_path}'")
        model.load_state_dict(torch.load(output_path, map_location=device))
        print(f"[Resume] Fine-tuning with lr={lr}")

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=3e-4)  # stronger L2
 
    warmup_epochs = 5
    def lr_lambda(epoch):
        if epoch < warmup_epochs:
            return (epoch + 1) / warmup_epochs
        progress = (epoch - warmup_epochs) / max(1, epochs - warmup_epochs)
        return 0.5 * (1 + np.cos(np.pi * progress))
 
    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)
 
    # Normalized class-balanced loss
    weights   = torch.tensor([1.0 / (c + 1) for c in class_counts])
    weights   = (weights / weights.sum()).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights, label_smoothing=0.1)
 
    best_val_acc     = 0.0
    patience         = 8
    patience_counter = 0
 
    for epoch in range(1, epochs + 1):
        model.train()
        train_loss = train_correct = 0
 
        for X, y in train_loader:
            X, y   = X.to(device), y.to(device)
            optimizer.zero_grad()
            logits = model(X)
            loss   = criterion(logits, y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            train_loss    += loss.item() * len(y)
            train_correct += (logits.argmax(1) == y).sum().item()
 
        scheduler.step()
 
        model.eval()
        val_correct = 0
        with torch.no_grad():
            for X, y in val_loader:
                logits       = model(X.to(device))
                val_correct += (logits.argmax(1) == y.to(device)).sum().item()
 
        t_acc = train_correct / train_n
        v_acc = val_correct   / val_n
        print(f"Epoch {epoch:3d}/{epochs}  train acc {t_acc:.3f}  |  val acc {v_acc:.3f}")
 
        if v_acc > best_val_acc:
            best_val_acc     = v_acc
            patience_counter = 0
            torch.save(model.state_dict(), output_path)
            print(f"  ✓ saved  (val acc {v_acc:.3f})")
        else:
            patience_counter += 1
            if patience_counter >= patience:
                print(f"\n[Early stopping] val acc hasn't improved in {patience} epochs.")
                break
 
    if not os.path.exists(output_path):
        print("[WARN] val acc never improved — saving final weights anyway")
        torch.save(model.state_dict(), output_path)
 
    print("\n[Loading best checkpoint for final validation]")
    model.load_state_dict(torch.load(output_path, map_location=device))
    validate_per_class(model, val_loader, DATASET_CLASSES, device)
    
    print(f"\nDone. Best val acc: {best_val_acc:.3f}  →  '{output_path}'")
    
 
### Spectrogram / inference area
 
_model_cache = {}

def validate_per_class(model, val_loader, class_list, device):
    model.eval()
    class_correct = [0] * len(class_list)
    class_total   = [0] * len(class_list)
    confused_pairs = Counter()

    with torch.no_grad():
        for X, y in val_loader:
            logits = model(X.to(device))
            preds  = logits.argmax(dim=1).cpu()
            for true, pred in zip(y, preds):
                class_total[true] += 1
                if true == pred:
                    class_correct[true] += 1
                else:
                    confused_pairs[(class_list[true], class_list[pred])] += 1

    print("\n[Per-Class Validation Accuracy]")
    print(f"  {'Class':<15} {'Correct':>8} {'Total':>8} {'Acc':>8}")
    print("  " + "-" * 43)

    struggling = []
    for i, cls in enumerate(class_list):
        if class_total[i] == 0:
            continue
        acc = class_correct[i] / class_total[i]
        flag = " ← struggling" if acc < 0.4 else ""
        print(f"  {cls:<15} {class_correct[i]:>8} {class_total[i]:>8} {acc:>8.2%}{flag}")
        if acc < 0.4:
            struggling.append(cls)

    print(f"\n[Top 5 Most Confused Pairs]")
    for (true_cls, pred_cls), count in confused_pairs.most_common(5):
        print(f"  {true_cls:<15} mistaken for  {pred_cls:<15}  {count}x")

    if struggling:
        print(f"\n[Warning] These classes are below 40% accuracy: {struggling}")
    
    return class_correct, class_total, confused_pairs


def resource_path(relative: str = "") -> str:
    if getattr(sys, 'frozen', False):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.realpath(__file__))
    return os.path.join(base, relative) if relative else base

def classify_instrument(y, sr, duration=1.0):
    global _model_cache
    # if model_path is None:
    model_path = resource_path("ds_cnn (3).pt")
    if model_path not in _model_cache:
        m = AudioCNN(n_classes=len(DATASET_CLASSES))
        m.load_state_dict(torch.load(model_path, map_location="cpu"))
        m.eval()
        _model_cache[model_path] = m
    model = _model_cache[model_path]

    n_mels      = 128
    hop_length  = 512
    target_len  = int(sr * duration)
    y = y[:target_len] if len(y) >= target_len else np.pad(y, (0, target_len - len(y)))

    # Channel 1 — mel
    mel    = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=n_mels, hop_length=hop_length)
    mel_db = librosa.power_to_db(mel, ref=np.max)
    mel_db = (mel_db - mel_db.mean()) / (mel_db.std() + 1e-6)

    # Channel 2 — MFCC
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=n_mels, hop_length=hop_length)
    mfcc = (mfcc - mfcc.mean()) / (mfcc.std() + 1e-6)

    # Channel 3 — spectral contrast
    contrast = librosa.feature.spectral_contrast(y=y, sr=sr, hop_length=hop_length)
    contrast = np.resize(contrast, (n_mels, contrast.shape[1]))
    contrast = (contrast - contrast.mean()) / (contrast.std() + 1e-6)

    # Align time axes and stack
    n_frames = mel_db.shape[1]
    mfcc     = mfcc[:, :n_frames]
    contrast = contrast[:, :n_frames]

    tensor = torch.tensor(
        np.stack([mel_db, mfcc, contrast], axis=0),
        dtype=torch.float32
    ).unsqueeze(0)  # add batch dim → (1, 3, n_mels, n_frames)

    with torch.no_grad():
        return DATASET_CLASSES[model(tensor).argmax(dim=1).item()]
 
 
def make_spectrogram(filepath, onset, out_d=None, f_name=None, n_mels=128,
                     n_frames=128, moe=1.0, save=False):
    y_onset, sr      = librosa.load(filepath, sr=None, offset=onset, duration=moe)
    instrument_label = classify_instrument(y_onset, sr)
 
    S    = librosa.feature.melspectrogram(y=y_onset, sr=sr, n_mels=n_mels, hop_length=512)
    S_db = librosa.power_to_db(S, ref=np.max)
    S_db = librosa.util.fix_length(S_db, size=n_frames, axis=1)
    S_db = (S_db - S_db.mean()) / (S_db.std() + 1e-6)
 
    if save:
        output_path = os.path.join(out_d, f_name + ".npy")
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        np.save(output_path, S_db.astype(np.float32))
 
    return S_db, instrument_label
 
 
def create_onsets(y, sr):#, filepath, out_dir):


    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    onset_times = librosa.onset.onset_detect(y=y, sr=sr, units='time')

    intensities = []
    for i, onset_time in enumerate(onset_times):
        onset_frame = librosa.time_to_frames(onset_time, sr=sr)
        intensities.append(float(onset_env[onset_frame]))


    # onset_env_norm = onset_env / (onset_env.max() + 1e-6)
    # dynamic_delta = min(0.1 * onset_env.std(), 0.04)
    # onset_times = librosa.onset.onset_detect(
    #     onset_envelope=onset_env_norm,
    #     sr=sr,
    #     delta=.1,
    #     wait=1,          # back to default, let delta do the filtering
    #     units='time'   # keep as frames, convert manually below
    # )

    print(f"Sample rate: {sr}  |  # onsets: {len(onset_times)}")
 
    # instruments = []
    # for i, onset_time in enumerate(onset_times):
    #     y_onset, sr_ = librosa.load(filepath, sr=None, offset=float(onset_time), duration=1.0)
    #     instruments.append(classify_instrument(y_onset, sr_))
 
    return onset_times, intensities

def process_parts(filename:str, duration:float=None, hop_length=512, min_seg_seconds=4):
    
    filepath = f"{filename}"
    # out_dir  = f"{filepath} Onsets"
    y, sr    = librosa.load(filepath, duration=duration)

    frame_len  = 2048
    rms        = librosa.feature.rms(y=y, frame_length=frame_len, hop_length=hop_length)[0]
    centroid   = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=hop_length)[0]
    onset_env  = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop_length)

    def norm(x): return (x - x.min()) / (x.max() - x.min() + 1e-6)
    def smooth(x, w=80): return np.convolve(x, np.ones(w)/w, mode='same')

    rms_s      = smooth(norm(rms))
    centroid_s = smooth(norm(centroid))
    onset_s    = smooth(norm(onset_env))

    # Relative thresholds
    e_lo  = np.percentile(rms_s, 25)
    e_mid = np.percentile(rms_s, 55)
    e_hi  = np.percentile(rms_s, 75)
    o_mid = np.percentile(onset_s, 60)
    o_hi  = np.percentile(onset_s, 80)
    c_mid = np.percentile(centroid_s, 50)

    def classify(e, c, o):
        if e < e_lo:
            return "low" #"intro/outro"
        elif o > o_hi and e > e_hi:
            return "high" #"drop/climax"
        elif o > o_mid and e > e_mid:
            return "medium" #"buildup/pre-drop"
        elif e > e_mid and c > c_mid:
            return "medium" #"verse/chorus"
        elif e < e_mid and o < o_mid:
            return "high" #"breakdown"
        else:
            return "transition"

    frame_labels = [classify(rms_s[i], centroid_s[i], onset_s[i])
                    for i in range(len(rms_s))]
    times = librosa.frames_to_time(np.arange(len(rms_s)), sr=sr, hop_length=hop_length)

    # --- Merge consecutive same-label frames into segments ---
    segments = []
    current_label = frame_labels[0]
    seg_start     = times[0]

    for i in range(1, len(frame_labels)):
        if frame_labels[i] != current_label:
            segments.append({
                "start": round(float(seg_start), 2),
                "end":   round(float(times[i]), 2),
                "label": current_label,         # ← single string, not a list
            })
            current_label = frame_labels[i]
            seg_start     = times[i]

    segments.append({
        "start": round(float(seg_start), 2),
        "end":   round(float(times[-1]), 2),
        "label": current_label,
    })

    # --- Absorb segments shorter than min_seg_seconds into their neighbor ---
    min_frames = min_seg_seconds
    merged = []
    for seg in segments:
        dur = seg["end"] - seg["start"]
        if merged and dur < min_frames:
            merged[-1]["end"] = seg["end"]   # absorb into previous
        else:
            merged.append(dict(seg))

    return pd.DataFrame(merged)

def get_bpm(filename:str):
    y,sr = librosa.load(f"{filename}")
    onset_env = librosa.onset.onset_strength(y=y, sr=sr)  # you already have this
    tempo, beats = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr)
    return tempo

def process_sounds(filepath:str, offset:float=0, duration:float=None):
    # filepath = f"{filepath}"
    # out_dir  = f"{filepath} Onsets"
    y, sr    = librosa.load(filepath, offset=offset, duration=duration)
 
    # if not os.path.isdir(out_dir):
    onset_times, intensities = create_onsets(y, sr)
    # else:
    #     onset_times, intensities = create_onsets(y, sr)
    #     print("Skipped, exists already")
    
    sounds = []
 
    print("Onset progress: ", end=" ")
    for i, onset_time in enumerate(onset_times):
        
        spectrogram, instrument_label = make_spectrogram(filepath, float(onset_time)+offset)
        
 
        window        = spectrogram[:, :5]
        #intensity_db  = librosa.amplitude_to_db(np.sqrt(np.mean(window ** 2)))
        intensity_db  = float(intensities[i])
        mean_spectrum = window.mean(axis=1)
        peak_bin      = np.argmax(mean_spectrum)
        mel_freqs     = librosa.mel_frequencies(n_mels=spectrogram.shape[0], fmin=0.0, fmax=sr/2)
        pitch_hz      = float(mel_freqs[peak_bin])
 
        sounds.append({
            "timestamp":  float(onset_time),
            "instrument": instrument_label,
            "intensity":  intensity_db,
            "pitch_hz":   pitch_hz,
        })
        # print("|", end="")


        pct = (i+1)/len(onset_times)*100
        print(f"\r{pct:.2f}% done; t={onset_time:.2f}: {instrument_label:>10} {intensity_db:>8.3f}dB {pitch_hz:>8.3f}hz" + " "*20, end="")

    # parts = process_parts(y, sr)    
    return pd.DataFrame(sounds)


def main():
    sounds_df,parts_df = process_sounds("brutalismo.mp3")
    print(sounds_df)
    print()
    print(parts_df)
    # print("\n[Song Segments]")
    # for seg in segments:
    #     duration = seg['end'] - seg['start']
    #     print(f"  {seg['start']:6.1f}s – {seg['end']:6.1f}s  ({duration:.1f}s)  →  {seg['label']}")
        
    # print("\n\nDictionary Results")
    
    # play_music = True
 
    # if play_music:
    #     print("Playing audio...")
    #     start_time = time.time()
    #     sounddevice.play(y, samplerate=sr)
 
    #     for result in results:
    #         while time.time() - start_time < result['timestamp']:
    #             time.sleep(1e-6)
    #         print(f"t={result['timestamp']:.3f}s\t\tinst={result['instrument']}\t\t"
    #               f"intensity={result['intensity']:.2f}\t\tpitch={result['pitch_hz']:.1f}Hz")
 
    #     sounddevice.wait()
    #     print("Audio playback finished.")
 
    # else:
    #     for result in results:
    #         print(f"t={result['timestamp']:.3f}s\t\tinst={result['instrument']}\t\t"
    #               f"intensity={result['intensity']:.1f}\t\tpitch={result['pitch_hz']:.1f}Hz")
    
 
 
if __name__ == "__main__": main()