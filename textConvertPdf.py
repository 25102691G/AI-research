#!/usr/bin/env python3
"""
文本文件转 PDF 工具
支持 Markdown、TXT 等文本格式转换为 PDF

用法:
    python textConvertPdf.py <input_file>
    
示例:
    python textConvertPdf.py AI研报_20260304.md
    python textConvertPdf.py report.txt
"""

import sys
import os
from pathlib import Path


def log_info(msg: str):
    print(f"[INFO] {msg}")


def log_error(msg: str):
    print(f"[ERROR] {msg}", file=sys.stderr)


def log_success(msg: str):
    print(f"[SUCCESS] {msg}")


def convert_to_pdf(input_path: Path, output_path: Path = None) -> Path:
    """
    将文本文件转换为 PDF
    
    Args:
        input_path: 输入文件路径（支持 .md, .txt 等文本格式）
        output_path: 输出 PDF 路径，默认为同名 .pdf
    
    Returns:
        生成的 PDF 文件路径
    """
    if not input_path.exists():
        raise FileNotFoundError(f"输入文件不存在: {input_path}")
    
    # 读取输入文件内容
    log_info(f"读取文件: {input_path}")
    with open(input_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    if not content.strip():
        raise ValueError("输入文件为空")
    
    # 确定输出路径
    if output_path is None:
        output_path = input_path.with_suffix(".pdf")
    
    log_info(f"输出路径: {output_path}")
    
    # 导入 weasyprint 进行转换
    try:
        import markdown
        from weasyprint import HTML, CSS
    except ImportError as e:
        raise ImportError(
            "缺少必要的依赖，请安装: pip install markdown weasyprint"
        ) from e
    
    # 根据文件类型决定处理方式
    suffix = input_path.suffix.lower()
    
    if suffix in ['.md', '.markdown']:
        # Markdown 转 HTML
        html_content = markdown.markdown(
            content,
            extensions=['tables', 'fenced_code', 'toc', 'nl2br']
        )
    else:
        # 纯文本处理：将换行转为 <br> 或 <p>
        # 简单处理：空行分隔段落
        paragraphs = content.split('\n\n')
        html_paragraphs = []
        for p in paragraphs:
            p = p.strip()
            if p:
                # 保留段落内的换行
                p = p.replace('\n', '<br>')
                html_paragraphs.append(f"<p>{p}</p>")
        html_content = '\n'.join(html_paragraphs)
    
    # 构建完整 HTML（带中文支持样式）
    html_with_style = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{input_path.stem}</title>
    <style>
        @page {{
            size: A4;
            margin: 2cm;
        }}
        body {{
            font-family: "Noto Sans CJK SC", "WenQuanYi Micro Hei", "Source Han Sans SC", 
                         "Microsoft YaHei", "SimHei", "DejaVu Sans", sans-serif;
            font-size: 11pt;
            line-height: 1.6;
            color: #333;
        }}
        h1 {{
            font-size: 20pt;
            color: #1a1a1a;
            border-bottom: 2px solid #0066cc;
            padding-bottom: 0.3em;
            margin-top: 0;
        }}
        h2 {{
            font-size: 16pt;
            color: #2a2a2a;
            border-bottom: 1px solid #ddd;
            padding-bottom: 0.2em;
        }}
        h3 {{
            font-size: 13pt;
            color: #3a3a3a;
        }}
        h4, h5, h6 {{
            font-size: 11pt;
            color: #444;
        }}
        code {{
            background-color: #f5f5f5;
            padding: 0.2em 0.4em;
            border-radius: 3px;
            font-family: "Consolas", "Monaco", "DejaVu Sans Mono", monospace;
            font-size: 10pt;
        }}
        pre {{
            background-color: #f8f8f8;
            padding: 1em;
            border-radius: 5px;
            overflow-x: auto;
            border: 1px solid #e0e0e0;
        }}
        pre code {{
            background: none;
            padding: 0;
            border: none;
        }}
        table {{
            border-collapse: collapse;
            width: 100%;
            margin: 1em 0;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 8px;
            text-align: left;
        }}
        th {{
            background-color: #f5f5f5;
            font-weight: bold;
        }}
        blockquote {{
            border-left: 4px solid #0066cc;
            margin: 1em 0;
            padding-left: 1em;
            color: #555;
            font-style: italic;
        }}
        ul, ol {{
            margin: 1em 0;
            padding-left: 2em;
        }}
        li {{
            margin: 0.3em 0;
        }}
        a {{
            color: #0066cc;
            text-decoration: none;
        }}
        a:hover {{
            text-decoration: underline;
        }}
        hr {{
            border: none;
            border-top: 1px solid #ddd;
            margin: 1.5em 0;
        }}
        img {{
            max-width: 100%;
            height: auto;
        }}
        p {{
            margin: 0.8em 0;
            text-align: justify;
        }}
    </style>
</head>
<body>
{html_content}
</body>
</html>"""
    
    # 生成 PDF
    log_info("正在生成 PDF，请稍候...")
    HTML(string=html_with_style).write_pdf(str(output_path))
    
    return output_path


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("错误: 请提供输入文件路径")
        sys.exit(1)
    
    input_file = sys.argv[1]
    input_path = Path(input_file).resolve()
    
    # 支持可选的输出路径
    output_path = None
    if len(sys.argv) >= 3:
        output_path = Path(sys.argv[2]).resolve()
    
    try:
        result_path = convert_to_pdf(input_path, output_path)
        log_success(f"PDF 生成成功: {result_path}")
        
        # 显示文件大小
        file_size = result_path.stat().st_size
        if file_size > 1024 * 1024:
            size_str = f"{file_size / (1024 * 1024):.2f} MB"
        elif file_size > 1024:
            size_str = f"{file_size / 1024:.2f} KB"
        else:
            size_str = f"{file_size} B"
        log_info(f"文件大小: {size_str}")
        
    except FileNotFoundError as e:
        log_error(str(e))
        sys.exit(1)
    except ImportError as e:
        log_error(str(e))
        sys.exit(1)
    except Exception as e:
        log_error(f"转换失败: {e}")
        import traceback
        log_error(traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()
