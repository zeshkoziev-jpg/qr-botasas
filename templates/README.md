# Shablon rasmlar

Bu papkaga 6 ta shablon rasmini qo'ying:

## 3D shablonlar (markazda oq ROMB bo'lishi kerak):
- elven_treetop.png
- botanical_maze.png
- flower_castle.png

## 2D shablonlar (markazda oq KVADRAT bo'lishi kerak):
- celestial_map.png
- clocks_city.png
- desert_town.png

## ⚠️ Koordinatalarni sozlash

Rasm o'lchamlarini bilish uchun:

`bash
python -c "from PIL import Image; img = Image.open('templates/elven_treetop.png'); print(img.size)"