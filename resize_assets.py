import os
import glob
import cv2

def main():
    # assets 폴더 경로 설정 (상대 경로)
    assets_dir = "./assets"
    
    if not os.path.exists(assets_dir):
        print(f"[오류] '{assets_dir}' 폴더를 찾을 수 없습니다. 경로를 확인해 주세요.")
        return

    # assets 폴더 안의 모든 png 파일 검색
    all_files = glob.glob(os.path.join(assets_dir, "*.png"))
    
    # 이미 만들어진 배율용 파일(_66, _83)을 제외한 오리지널(베이스) 파일만 선정
    base_files = []
    for path in all_files:
        fname = os.path.basename(path)
        if fname.endswith("_66.png") or fname.endswith("_83.png"):
            continue
        base_files.append(path)

    if not base_files:
        print("[안내] 변환할 원본 PNG 이미지가 assets 폴더에 없습니다.")
        return

    print(f"총 {len(base_files)}개의 원본 이미지를 찾았습니다.")
    print("모든 원본에 대해 100%용(_66) 및 125%용(_83) 이미지를 생성합니다...\n")

    # 배율 설정
    targets = [
        {"suffix": "_66", "scale": 0.667, "desc": "100% 모니터용 (0.67배)"},
        {"suffix": "_83", "scale": 0.833, "desc": "125% 노트북용 (0.83배)"}
    ]

    success_count = 0
    for path in base_files:
        filename = os.path.basename(path)
        name_part, ext = os.path.splitext(filename)
        
        # 이미지 읽기
        img = cv2.imread(path)
        if img is None:
            print(f"  - [실패] {filename}을(를) 읽을 수 없습니다.")
            continue
            
        print(f"▶ 원본: {filename} ({img.shape[1]}x{img.shape[0]})")
        
        # 각 배율별로 이미지 생성
        for t in targets:
            new_width = int(img.shape[1] * t["scale"])
            new_height = int(img.shape[0] * t["scale"])
            
            # Lanczos 보간법을 사용하여 픽셀 뭉개짐(Aliasing) 최소화하면서 고화질 축소
            resized_img = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_LANCZOS4)
            
            # 새 파일명 및 경로 설정
            new_filename = f"{name_part}{t['suffix']}{ext}"
            new_path = os.path.join(assets_dir, new_filename)
            
            # 저장
            cv2.imwrite(new_path, resized_img)
            print(f"  └─ 생성 완료: {new_filename} ({new_width}x{new_height}) - {t['desc']}")
            success_count += 1
            
        print()

    print(f"=== 작업 완료! 총 {success_count}개의 배율 축소 파일이 성공적으로 생성되었습니다. ===")

if __name__ == "__main__":
    main()
