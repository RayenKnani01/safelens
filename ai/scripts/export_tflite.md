# Export du détecteur pour le téléphone (TFLite)

Ultralytics n'exporte en TFLite que sous Linux ou macOS. Sous Windows, on passe par ONNX :

1. Sur le PC (Windows) : `python -c "from ultralytics import YOLO; YOLO('ai/service/models/safelens_yolo11n.pt').export(format='onnx', imgsz=640, opset=17, simplify=True)"`
2. Sous Linux (WSL ou une machine Linux) : `pip install tensorflow-cpu onnx2tf onnx onnxruntime onnx_graphsurgeon sng4onnx psutil ai-edge-litert` puis `onnx2tf -i safelens_yolo11n.onnx -o out -nuo -osd`
3. Copier `out/safelens_yolo11n_float32.tflite` dans l'app mobile : `assets/models/safelens_yolo11n_640.tflite`.

Vérification : la sortie TFLite ne diffère de l'ONNX que de 0,004 au plus (`ai/scripts/check_tflite.py`).
Entrée [1, 640, 640, 3] (RVB 0–1, letterbox gris 114) ; sortie [1, 12, 8400] = cx, cy, w, h (pixels) + 8 scores.
