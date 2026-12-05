# Гибридный ИИ-модуль — бесплатный
# В Colab загрузит маленькую русскую модель токсичности
# Если модель недоступна — работает fallback на правилах

_model = None

def get_model():
    global _model
    if _model is None:
        try:
            from transformers import pipeline
            _model = pipeline("text-classification", model="cointegrated/rubert-tiny2-toxicity")
        except Exception as e:
            print("AI недоступен, используем правила:", e)
            _model = False
    return _model

def analyze(text: str):
    model = get_model()
    if not model:
        # fallback: простые эвристики
        bad = ["лох", "дурак", "мошенник", "развод"]
        score = sum(w in text.lower() for w in bad) / 5
        return {"label": "toxic" if score > 0.2 else "ok", "score": score}
    try:
        res = model(text[:512])[0]
        return {"label": res["label"], "score": float(res["score"])}
    except:
        return {"label": "ok", "score": 0}
