import numpy as np, onnxruntime as ort, tensorflow as tf
from PIL import Image
import sys
img = Image.open(sys.argv[1]).convert('RGB').resize((640, 640))
x = np.asarray(img, dtype=np.float32)[None] / 255.0
o = ort.InferenceSession('safelens_yolo11n.onnx').run(None, {'images': x.transpose(0, 3, 1, 2)})[0]
for name in ['out/safelens_yolo11n_float32.tflite']:
    it = tf.lite.Interpreter(model_path=name); it.allocate_tensors()
    i, out = it.get_input_details()[0], it.get_output_details()[0]
    print(name, i['shape'], i['dtype'], out['shape'])
    it.set_tensor(i['index'], x if list(i['shape'])[-1] == 3 else x.transpose(0, 3, 1, 2)); it.invoke()
    t = it.get_tensor(out['index'])
    if t.shape != o.shape: t = t.transpose(0, 2, 1)
    print('max abs diff', float(np.abs(t - o).max()))
    labels = ["person", "helmet", "no_helmet", "vest", "no_vest", "fire", "smoke", "spill"]
    s = t[0, 4:, :]; best = s.max(0); cls = s.argmax(0)
    keep = best > 0.4
    print('detections >0.4:', sorted({labels[c] for c in cls[keep]}), 'coords scale sample', t[0, :4, keep][:2] if keep.any() else None)
