"""
Bộ tool giải mã & trích xuất TOÀN BỘ dữ liệu từ file JS của nshm.
Chạy lệnh:
    python decode_all.py
Hoặc double-click file decode_all.bat.

Kết quả xuất ra trong thư mục: nshm/decoded/
  - main.formatted.js      : Toàn bộ source JS đã giải mã Unicode + xuống dòng/thụt lề dễ đọc
  - labels.zh.txt          : Tất cả nhãn/từ khóa tiếng Trung duy nhất
  - summary_report.txt     : Báo cáo tổng hợp (PVE/PVP getEquipmentBuff, getSchoolBuff,
                             Nội công, Chu thiên, Võ uẩn, Độc trân, Phó bản/Boss...)
  - buff_catalog.json      : Toàn bộ các lệnh setBuff(...) trích ra từ source code
  - equipment_maps.txt     : Tất cả bảng chỉ số trang bị / độc trân / boss
"""
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_INPUT = os.path.join(SCRIPT_DIR, 'js', 'main-WTF6WA6Z.js')
OUT_DIR = os.path.join(SCRIPT_DIR, 'decoded')


def decode_unicode_escapes(text: str) -> str:
    """Giải mã \\uXXXX sang ký tự UTF-8, bỏ qua UTF-16 surrogates."""
    def _replace(match: re.Match) -> str:
        code = int(match.group(1), 16)
        if 0xD800 <= code <= 0xDFFF:
            return match.group(0)
        return chr(code)

    return re.sub(r'\\u([0-9a-fA-F]{4})', _replace, text)


def light_format_js(code: str) -> str:
    """Beautify nhẹ cho JS đã minify (xuống dòng sau ; { } để dễ đọc & tìm kiếm)."""
    out = []
    indent = 0
    in_str = None
    escape = False
    i = 0
    n = len(code)
    while i < n:
        ch = code[i]
        if in_str:
            out.append(ch)
            if escape:
                escape = False
            elif ch == '\\':
                escape = True
            elif ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ('"', "'", '`'):
            in_str = ch
            out.append(ch)
            i += 1
            continue
        if ch == '{':
            out.append('{\n')
            indent += 1
            out.append('  ' * min(indent, 12))
        elif ch == '}':
            indent = max(0, indent - 1)
            out.append('\n' + '  ' * min(indent, 12) + '}')
        elif ch == ';':
            out.append(';\n' + '  ' * min(indent, 12))
        else:
            out.append(ch)
        i += 1
    return ''.join(out)


def extract_brace_block(text: str, start_brace_idx: int, max_len: int = 12000) -> str:
    """Lấy đúng khối {...} cân bằng dấu ngoặc kể từ start_brace_idx."""
    depth = 0
    in_str = None
    escape = False
    end = min(len(text), start_brace_idx + max_len)
    for i in range(start_brace_idx, end):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == '\\':
                escape = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ('"', "'", '`'):
            in_str = ch
        elif ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return text[start_brace_idx:i + 1]
    return text[start_brace_idx:end]


def extract_named_methods(text: str, method_names: list[str]) -> list[tuple[str, int, str]]:
    results = []
    for name in method_names:
        for m in re.finditer(rf'\b{re.escape(name)}\s*\([^)]*\)\s*\{{', text):
            brace_idx = m.end() - 1
            block = extract_brace_block(text, brace_idx, max_len=20000)
            results.append((name, m.start(), m.group(0)[:-1] + block))
    return results


def main():
    input_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_INPUT
    if not os.path.isfile(input_path):
        print(f'[Lỗi] Không tìm thấy file: {input_path}')
        sys.exit(1)

    os.makedirs(OUT_DIR, exist_ok=True)
    print(f'[1/5] Đang đọc và giải mã Unicode: {input_path}')
    with open(input_path, 'r', encoding='utf-8', errors='ignore') as f:
        raw = f.read()

    decoded = decode_unicode_escapes(raw)

    # Lưu bản raw đã giải mã (giữ nguyên cho tương thích script cũ)
    decoded_raw_path = os.path.join(SCRIPT_DIR, 'main.decoded.js')
    with open(decoded_raw_path, 'w', encoding='utf-8') as f:
        f.write(decoded)

    # Lưu danh sách nhãn tiếng Trung
    print('[2/5] Đang trích xuất nhãn tiếng Trung...')
    labels = sorted(set(m.strip() for m in re.findall(r'[\u4e00-\u9fff]{2,24}', decoded)))
    labels_path = os.path.join(OUT_DIR, 'labels.zh.txt')
    with open(labels_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(labels) + '\n')

    # Beautify toàn bộ JS
    print('[3/5] Đang format toàn bộ source JS (có thể mất vài giây)...')
    formatted = light_format_js(decoded)
    formatted_path = os.path.join(OUT_DIR, 'main.formatted.js')
    with open(formatted_path, 'w', encoding='utf-8') as f:
        f.write(formatted)

    # Trích xuất các hàm tính buff PVE / PVP quan trọng
    print('[4/5] Đang trích xuất các khối công thức PVE/PVP, trang bị, nội công, võ uẩn...')
    method_names = [
        'getEquipmentBuff',
        'getSchoolBuff',
        'getSundayBuff',
        'getInternalSkillBuff',
        'getWuYunBuff',
        'getSkillBuff',
        'getOtherBuff',
        'getPVEBuff',
        'getPVPBuff',
    ]
    blocks = extract_named_methods(decoded, method_names)
    report_path = os.path.join(OUT_DIR, 'summary_report.txt')
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(f'NSHM FULL DECODE REPORT\nSource: {input_path}\nChars: {len(decoded):,}\n')
        f.write('=' * 80 + '\n\n')
        for name, pos, code in blocks:
            tag = 'PVP (sau offset 1.3M)' if pos > 1_300_000 else 'PVE (trước offset 1.3M)'
            f.write(f'### {name} | offset={pos:,} | {tag}\n')
            f.write(light_format_js(code))
            f.write('\n\n' + '-' * 80 + '\n\n')

    # Trích xuất toàn bộ setBuff(...) để tra cứu nhanh
    print('[5/5] Đang trích xuất danh mục setBuff(...) và bản đồ trang bị...')
    setbuff_items = []
    for m in re.finditer(r'setBuff\(([^;)]{1,260})\)', decoded):
        pos = m.start()
        setbuff_items.append({
            'offset': pos,
            'scope': 'PVP' if pos > 1_300_000 else 'PVE',
            'call': m.group(0),
        })
    buff_json_path = os.path.join(OUT_DIR, 'buff_catalog.json')
    with open(buff_json_path, 'w', encoding='utf-8') as f:
        json.dump(setbuff_items, f, ensure_ascii=False, indent=2)

    # Trích xuất các mục độc trân / trang bị có t.set("Lv.
    equip_lines = re.findall(r'[^;{]{0,220}t\.set\("[^"]+",e\)', decoded)
    equip_path = os.path.join(OUT_DIR, 'equipment_maps.txt')
    with open(equip_path, 'w', encoding='utf-8') as f:
        for line in equip_lines:
            f.write(line.strip() + '\n')

    print('\n[HOÀN TẤT] Tất cả file đã xuất vào:', OUT_DIR)
    print(f'  - main.decoded.js       ({len(decoded):,} ký tự)')
    print(f'  - decoded/main.formatted.js ({len(formatted):,} ký tự)')
    print(f'  - decoded/labels.zh.txt ({len(labels):,} nhãn)')
    print(f'  - decoded/summary_report.txt ({len(blocks)} hàm công thức)')
    print(f'  - decoded/buff_catalog.json  ({len(setbuff_items)} lệnh setBuff)')
    print(f'  - decoded/equipment_maps.txt ({len(equip_lines)} trang bị/mục)')


if __name__ == '__main__':
    main()
