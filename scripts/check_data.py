import os
import cv2
import numpy as np
import matplotlib.pyplot as plt

IMG_DIR = "dataset/images"
MASK_DIR = "masks"

# ----------------------------
# Check mask statistics
# ----------------------------

mask_files = [f for f in os.listdir(MASK_DIR) if f.endswith(".png")]

total = len(mask_files)
has_tumor = 0
tumor_pixel_ratios = []

for mf in mask_files:
    mask = cv2.imread(os.path.join(MASK_DIR, mf), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        continue
    positive = np.sum(mask > 127)
    total_px = mask.size
    ratio = positive / total_px
    if positive > 0:
        has_tumor += 1
        tumor_pixel_ratios.append(ratio)

print(f"Total masks:           {total}")
print(f"Masks WITH tumor:      {has_tumor} ({100*has_tumor/total:.1f}%)")
print(f"Masks without tumor:   {total - has_tumor} ({100*(total-has_tumor)/total:.1f}%)")
if tumor_pixel_ratios:
    print(f"Avg tumor area:        {100*np.mean(tumor_pixel_ratios):.2f}% of image")
    print(f"Min tumor area:        {100*np.min(tumor_pixel_ratios):.2f}%")
    print(f"Max tumor area:        {100*np.max(tumor_pixel_ratios):.2f}%")

# ----------------------------
# Show 6 random tumor samples
# ----------------------------

tumor_masks = [mf for mf in mask_files
               if np.sum(cv2.imread(os.path.join(MASK_DIR, mf), cv2.IMREAD_GRAYSCALE) > 127) > 0]

samples = np.random.choice(tumor_masks, min(6, len(tumor_masks)), replace=False)

fig, axes = plt.subplots(2, 6, figsize=(18, 6))
fig.suptitle("Sample images with their masks — check these look correct", fontsize=13)

for i, mf in enumerate(samples):
    stem = os.path.splitext(mf)[0]

    # find matching image (try .jpg and .jpeg)
    img_path = None
    for ext in [".jpg", ".jpeg"]:
        p = os.path.join(IMG_DIR, stem + ext)
        if os.path.exists(p):
            img_path = p
            break

    mask = cv2.imread(os.path.join(MASK_DIR, mf), cv2.IMREAD_GRAYSCALE)

    if img_path:
        img = cv2.imread(img_path)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = cv2.resize(img, (256, 256))
        axes[0][i].imshow(img)
    else:
        axes[0][i].text(0.5, 0.5, "image\nnot found", ha="center", va="center")

    axes[0][i].set_title(stem[:12], fontsize=8)
    axes[0][i].axis("off")

    mask_resized = cv2.resize(mask, (256, 256))
    axes[1][i].imshow(mask_resized, cmap="gray")
    axes[1][i].axis("off")

plt.tight_layout()
plt.savefig("data_check.png", dpi=100)
plt.show()
print("\nSaved to data_check.png")