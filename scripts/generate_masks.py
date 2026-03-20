import os
import json
import cv2
import numpy as np

IMG_DIR = "dataset/images"
ANN_DIR = "dataset/annotations"
MASK_DIR = "masks"

os.makedirs(MASK_DIR, exist_ok=True)

ok = 0
skipped = 0
no_ann = 0

for img_name in sorted(os.listdir(IMG_DIR)):

    if not (img_name.endswith(".jpg") or img_name.endswith(".jpeg")):
        continue

    stem = os.path.splitext(img_name)[0]
    ann_file = os.path.join(ANN_DIR, stem + ".json")
    mask_path = os.path.join(MASK_DIR, stem + ".png")

    # ---- No annotation → blank mask (no-tumor image) ----
    if not os.path.exists(ann_file):
        img = cv2.imread(os.path.join(IMG_DIR, img_name))
        if img is None:
            skipped += 1
            continue
        h, w = img.shape[:2]
        cv2.imwrite(mask_path, np.zeros((h, w), dtype=np.uint8))
        no_ann += 1
        continue

    # ---- Load annotation ----
    with open(ann_file) as f:
        data = json.load(f)

    # Use dimensions from JSON — more reliable than reading the image
    h = data["imageHeight"]
    w = data["imageWidth"]
    mask = np.zeros((h, w), dtype=np.uint8)

    for shape in data["shapes"]:

        pts = np.array(shape["points"], dtype=np.float32)

        if shape["shape_type"] == "polygon":
            pts_int = pts.astype(np.int32)
            cv2.fillPoly(mask, [pts_int], 255)

        elif shape["shape_type"] == "rectangle":
            # labelme rectangle: points = [[x1,y1], [x2,y2]]
            x1, y1 = pts[0]
            x2, y2 = pts[1]
            # Ensure correct ordering (in case labelme stored them reversed)
            x1, x2 = int(min(x1, x2)), int(max(x1, x2))
            y1, y2 = int(min(y1, y2)), int(max(y1, y2))
            cv2.rectangle(mask, (x1, y1), (x2, y2), 255, -1)

    cv2.imwrite(mask_path, mask)
    ok += 1

print(f"Done.")
print(f"  Annotated masks generated: {ok}")
print(f"  Blank masks (no annotation): {no_ann}")
print(f"  Skipped (unreadable): {skipped}")