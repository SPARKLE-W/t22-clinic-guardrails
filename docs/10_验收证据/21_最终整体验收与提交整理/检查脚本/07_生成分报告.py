"""Generate independent course reports from Markdown sources and optional personal text."""
import argparse
import json
import os
from shutil import copyfile
from urllib.parse import unquote, urlsplit, urlunsplit
import subprocess
from pathlib import Path
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[4]
SOURCES = ROOT / 'docs/11_最终提交候选'
REPORTS = [('02_需求报告.md','01_需求规格说明书'), ('03_设计报告.md','02_系统设计报告'), ('04_测试报告.md','03_系统测试报告'), ('05_AI规格说明.md','04_AI可执行规格说明')]


def apply_format(path, title, identity, source, bundle_root):
    doc = Document(path)
    if bundle_root is not None:
        for relation in doc.part.rels.values():
            if relation.reltype != RT.HYPERLINK or not relation.is_external:
                continue
            link = urlsplit(relation.target_ref)
            if link.scheme or link.netloc or not link.path:
                continue
            resolved = (source.parent / unquote(link.path)).resolve()
            if not resolved.is_relative_to(bundle_root) or not resolved.exists():
                raise ValueError(f'Invalid report link in {source.name}: {relation.target_ref}')
            target = Path(os.path.relpath(resolved, path.parent)).as_posix()
            # Word passes local addresses through Windows file-URL handling.
            # Keep Unicode literal so Office does not escape its percent-encoded bytes again.
            target = (target.replace('%', '%25').replace(' ', '%20')
                            .replace('#', '%23').replace('?', '%3F'))
            relation._target = urlunsplit(('', '', target, link.query, link.fragment))
    for section in doc.sections:
        section.page_width, section.page_height = Cm(21), Cm(29.7)
        section.top_margin = section.bottom_margin = Cm(2.5)
        section.left_margin, section.right_margin = Cm(3), Cm(2.5)
    for name,size,font in [('Normal',12,'宋体'),('Body Text',12,'宋体'),('First Paragraph',12,'宋体'),('Heading 1',16,'黑体'),('Heading 2',14,'黑体'),('Heading 3',12,'黑体')]:
        if name not in doc.styles:
            continue
        style = doc.styles[name]
        style.font.name = 'Times New Roman'
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0,0,0)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), font)
        fmt = style.paragraph_format
        fmt.space_after = Pt(0)
        fmt.line_spacing = 1.5
        if name in ('Normal','Body Text','First Paragraph'):
            fmt.first_line_indent = Pt(24)
            fmt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        else:
            style.font.bold = True
            style.font.italic = False
            fmt.first_line_indent = Pt(0)
            fmt.space_before,fmt.space_after = Pt(12),Pt(6)
            fmt.keep_with_next = True
    for para in doc.paragraphs:
        if para.style.name in ('Source Code', 'Verbatim'):
            para.alignment = WD_ALIGN_PARAGRAPH.LEFT
            para.paragraph_format.first_line_indent = Pt(0)
            para.paragraph_format.line_spacing = 1.1
            for run in para.runs:
                run.font.name = 'Consolas'
                run.font.size = Pt(9)
        if para.style.name == 'Heading 1' and para.text.startswith(('1. ', '7. 验收对照')):
            para.paragraph_format.page_break_before = True
        if para.text.startswith('表') and len(para.text)<80:
            para.paragraph_format.keep_with_next = True
            para.paragraph_format.first_line_indent = Pt(0)
        if para._p.xpath('.//w:drawing'):
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            para.paragraph_format.first_line_indent = Pt(0)
    for table in doc.tables:
        if len(table.columns) == 4 and table.cell(0, 0).text == '操作':
            table.autofit = False
            for column, width in zip(table.columns, (2.4, 4.6, 4.3, 4.2)):
                column.width = Cm(width)
                for cell in column.cells:
                    cell.width = Cm(width)
        for index,row in enumerate(table.rows):
            row_properties = row._tr.get_or_add_trPr()
            row_properties.append(OxmlElement('w:cantSplit'))
            if index == 0:
                row_properties.append(OxmlElement('w:tblHeader'))
            first_cell = row.cells[0]
            for para in first_cell.paragraphs:
                if para.text.startswith(('FR-', 'AC-')):
                    for run in para.runs:
                        if run.text.startswith(('FR-', 'AC-')):
                            run.text = run.text.replace('-', '‑', 1)
            for cell in row.cells:
                for para in cell.paragraphs:
                    para.paragraph_format.first_line_indent=Pt(0)
                    para.paragraph_format.line_spacing=1.15
                    if index==0: para.paragraph_format.keep_with_next=True
                    for run in para.runs: run.font.size=Pt(10.5)
    section = doc.sections[0]
    section.different_first_page_header_footer = True
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement('w:fldSimple'); field.set(qn('w:instr'),'PAGE'); footer._p.append(field)
    anchor=doc.paragraphs[0]
    def line(text,size,bold=False,before=0,after=15):
        para=anchor.insert_paragraph_before(text)
        para.alignment=WD_ALIGN_PARAGRAPH.CENTER
        fmt=para.paragraph_format
        fmt.first_line_indent=Pt(0);fmt.space_before=Pt(before);fmt.space_after=Pt(after)
        for run in para.runs:
            run.bold=bold;run.font.size=Pt(size);run.font.name='Times New Roman'
            run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'黑体' if bold else '宋体')
        return para
    line('课 程 实 验 报 告',26,True,70,40)
    line(title,18,True,0,55)
    for label,value in [('课程名称','软件设计与开发实验'),('专业班级',identity.get('class','')),('学号',identity.get('student_id','')),('姓名',identity.get('name','')),('指导教师',identity.get('teacher','')),('报告日期',identity.get('date',''))]:
        line(label+'：'+value,14,False,0,16)
    end=line('',12);end.add_run().add_break(__import__('docx').enum.text.WD_BREAK.PAGE)
    for node in list(doc._element.body):
        if node.tag == qn('w:sdt'):
            end._p.addnext(node)
            break
    doc.save(path)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--identity-file',type=Path,required=True)
    parser.add_argument('--personal-source',type=Path)
    parser.add_argument('--bundle-root',type=Path)
    args=parser.parse_args()
    identity=json.loads(args.identity_file.read_text(encoding='utf-8-sig'))
    args.output_dir.mkdir(parents=True,exist_ok=True)
    bundle_root = args.bundle_root.resolve() if args.bundle_root else None
    sources = bundle_root / SOURCES.relative_to(ROOT) if bundle_root else SOURCES
    reports = [(sources / source, name) for source, name in REPORTS]
    for source,name in reports:
        target=args.output_dir/(name+'.docx')
        lines = source.read_text(encoding='utf-8').splitlines()
        if not lines or not lines[0].startswith('# '):
            raise ValueError(f'Missing title in {source.name}')
        # Cover already contains the title. Promote chapters and sections into the two TOC levels.
        markdown = '\n'.join(lines[1:])
        subprocess.run(['pandoc','-f','gfm','-t','docx','--standalone','--toc','--toc-depth=2',
                        '--shift-heading-level-by=-1','--metadata=toc-title:目录',
                        '--resource-path='+str(source.parent),'-o',str(target)],
                       input=markdown.encode('utf-8'),check=True)
        apply_format(target, name[3:], identity, source, bundle_root)
        print(target)
    if args.personal_source:
        if not args.personal_source.is_file() or args.personal_source.suffix.lower() != '.docx':
            parser.error('--personal-source must be the finalized student DOCX')
        target = args.output_dir / '05_AI时代软件开发个人总结.docx'
        copyfile(args.personal_source, target)
        print(target)

if __name__=='__main__':
    main()
