"""Generate independent course reports from Markdown sources and optional personal text."""
import argparse
import json
import subprocess
from pathlib import Path
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[4]
SOURCES = ROOT / 'docs/11_最终提交候选'
REPORTS = [('02_需求报告.md','01_需求规格说明书'), ('03_设计报告.md','02_系统设计报告'), ('04_测试报告.md','03_系统测试报告'), ('05_AI规格说明.md','04_AI可执行规格说明')]


def apply_format(path, title, identity):
    doc = Document(path)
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
        if para.text.startswith('表') and len(para.text)<80:
            para.paragraph_format.keep_with_next = True
            para.paragraph_format.first_line_indent = Pt(0)
        if para._p.xpath('.//w:drawing'):
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            para.paragraph_format.first_line_indent = Pt(0)
    for table in doc.tables:
        for index,row in enumerate(table.rows):
            if index == 0:
                tag=OxmlElement('w:tblHeader'); row._tr.get_or_add_trPr().append(tag)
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
            heading=OxmlElement('w:p')
            run=OxmlElement('w:r')
            text=OxmlElement('w:t');text.text='目　录';run.append(text);heading.append(run)
            node.addprevious(heading)
            break
    doc.save(path)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--identity-file',type=Path,required=True)
    parser.add_argument('--personal-source',type=Path)
    args=parser.parse_args()
    identity=json.loads(args.identity_file.read_text(encoding='utf-8-sig'))
    args.output_dir.mkdir(parents=True,exist_ok=True)
    reports=[(SOURCES / source,name) for source,name in REPORTS]
    if args.personal_source:
        if not args.personal_source.is_file(): raise SystemExit('Personal summary file missing')
        reports.append((args.personal_source,'05_AI时代软件开发个人总结'))
    for source,name in reports:
        target=args.output_dir/(name+'.docx')
        subprocess.run(['pandoc',str(source),'-f','gfm','-t','docx','--standalone','--toc','--toc-depth=2','--metadata=toc-title:目录','--resource-path='+str(source.parent),'-o',str(target)],check=True)
        apply_format(target,name[3:],identity)
        print(target)

if __name__=='__main__':
    main()
