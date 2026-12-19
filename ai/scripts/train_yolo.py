"""Entraînement YOLO11 (transfer learning) sur le jeu fusionné. À lancer sur Colab avec GPU."""
from ultralytics import YOLO

model = YOLO("yolo11n.pt")  # petit modèle, exportable sur mobile
model.train(data="ai/datasets/data.yaml", epochs=50, imgsz=640, batch=16, project="ai/runs", name="safelens")
metrics = model.val(split="test")
print("mAP@0.5 :", metrics.box.map50)
model.export(format="tflite")  # pour l'application mobile (Sprint 8)
