"""
Script utilitário para converter logo.png ou logo.jpg em icone.ico multi-resolução para o Windows.
"""
import sys
from pathlib import Path

def converter_para_ico():
    base_dir = Path(__file__).resolve().parent
    
    # Procura por logo.png ou logo.jpg
    candidatos = [
        base_dir / "logo.png",
        base_dir / "logo.jpg",
        base_dir / "logo.jpeg",
        base_dir / "icone.png"
    ]
    
    img_path = None
    for cand in candidatos:
        if cand.exists():
            img_path = cand
            break
            
    if not img_path:
        print("[INFO] Nenhuma imagem (logo.png/logo.jpg) encontrada para converter.")
        if (base_dir / "icone.ico").exists():
            print("[OK] Arquivo 'icone.ico' já existe e será utilizado.")
        return

    try:
        from PIL import Image
    except ImportError:
        print("[ERRO] Biblioteca Pillow não instalada. Execute: pip install Pillow")
        return

    try:
        img = Image.open(img_path)
        img = img.convert("RGBA")
        
        icon_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
        output_ico = base_dir / "icone.ico"
        img.save(output_ico, format="ICO", sizes=icon_sizes)
        print(f"[SUCESSO] Ícone gerado com sucesso a partir de {img_path.name} em: {output_ico.name}")
    except Exception as e:
        print(f"[ERRO] Falha ao converter imagem para .ico: {e}")

if __name__ == "__main__":
    converter_para_ico()
