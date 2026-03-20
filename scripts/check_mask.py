import cv2
import numpy as np
import matplotlib.pyplot as plt

img = cv2.imread("dataset/images/IMG000037.jpeg")
img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
img = cv2.resize(img, (256, 256))

mask = cv2.imread("masks/IMG000037.png", cv2.IMREAD_GRAYSCALE)
mask = cv2.resize(mask, (256, 256))

fig, axes = plt.subplots(1, 2, figsize=(8, 4))
axes[0].imshow(img)
axes[0].set_title("X-ray")
axes[0].axis("off")
axes[1].imshow(mask, cmap="gray")
axes[1].set_title("Ground truth mask")
axes[1].axis("off")
plt.show()