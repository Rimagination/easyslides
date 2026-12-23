import json
from zipfile import ZipFile

import pytest
from PIL import Image
from pptx import Presentation
from pptx.util import Pt

from scripts.pptx_edit import apply_edits, inspect_deck
from scripts.render_pptx_png import render_pptx_to_png


@pytest.fixture
def source(tmp_path):
    p = Presentation()
    image = tmp_path / "old.png"
    Image.new("RGB",(20,20),"red").save(image)
    for page in range(1,4):
        slide = p.slides.add_slide(p.slide_layouts[6])
        group = slide.shapes.add_group_shape()
        group.name = "labels"
        label = group.shapes.add_textbox(Pt(40),Pt(30),Pt(320),Pt(56))
        label.name = "detail"
        label.text_frame.word_wrap = False
        para = label.text_frame.paragraphs[0]
        for text in ("保留有效",f"记录{page}"):
            r = para.add_run()
            r.font.size = Pt(18)
            r.text = text
        para.runs[1].font.italic = True
        obj = slide.shapes.add_table(2,2,Pt(20),Pt(150),Pt(320),Pt(120))
        obj.name = "data"
        for i, values in enumerate([["点位","六月"],["河口","94.6"]]):
            for j, value in enumerate(values):
                cell = obj.table.cell(i,j)
                cell.text = value
                cell.text_frame.paragraphs[0].runs[0].font.bold = True
        slide.shapes.add_picture(str(image),Pt(380),Pt(120)).name = "photo"
        slide.notes_slide.notes_text_frame.text = "untouched"
    # Display the third slide first, without renaming its package part.
    ids = p.slides._sldIdLst
    ids.insert(0,ids[-1])
    path = tmp_path / "source.pptx"
    p.save(path)
    return path


def test_local_edit_crosses_runs_in_group_and_preserves_other_parts(source, tmp_path):
    inv = inspect_deck(source,1)
    assert inv["slides"][0]["part"] == "ppt/slides/slide3.xml"
    target = tmp_path / "patch.pptx"
    plan = {"source_sha256":inv["source_sha256"],"edits":[
        {"slide":1,"name":"detail","group_path":["labels"],"match":"有效记录",
         "style":{"bold":True,"east_asian":"微软雅黑","latin":"Arial","color":"#112233"}},
        {"slide":1,"name":"data","row":"河口","column":"六月","expected":"94.6","text":"94.8"},
        {"slide":1,"name":"data","column":2,"align":"right","valign":"middle",
         "borders":{"left":None,"bottom":{"color":"ABCDEF","width_pt":.5}}}]}
    assert apply_edits(source,plan)["dry_run"]
    report = apply_edits(source,plan,target)
    assert report["changed_slides"] == [1]
    with ZipFile(source) as a, ZipFile(target) as b:
        assert a.namelist()==b.namelist()
        assert [k for k in a.namelist() if a.read(k)!=b.read(k)] == ["ppt/slides/slide3.xml"]
    slide = Presentation(target).slides[0]
    runs = slide.shapes[0].shapes[0].text_frame.paragraphs[0].runs
    assert [r.text for r in runs] == ["保留","有效","记录","3"]
    assert [r.font.bold for r in runs] == [None,True,True,None]
    assert runs[-1].font.italic and runs[-2].font.italic
    assert runs[1].font.name == "Arial" and runs[1].font.color.rgb == (17,34,51)
    table = slide.shapes[1].table
    cell = table.cell(1,1)
    assert cell.text=="94.8" and cell.text_frame.paragraphs[0].runs[0].font.bold
    assert 'algn="r"' in cell._tc.xml and 'anchor="ctr"' in cell._tc.xml
    assert "ABCDEF" in cell._tc.xml and "ABCDEF" not in table.cell(1,0)._tc.xml
    assert slide.notes_slide.notes_text_frame.text=="untouched"
    with pytest.raises(ValueError,match="changed"):
        apply_edits(target,plan)


def test_replace_shared_picture_is_local(source,tmp_path):
    photo=tmp_path/"new.png"
    Image.new("RGB",(20,20),"blue").save(photo)
    out=tmp_path/"out.pptx"
    apply_edits(source,{"edits":[{"slide":1,"name":"photo","image":"new.png"}]},out,plan_dir=tmp_path)
    slides=Presentation(out).slides
    assert slides[0].shapes[2].image.blob == photo.read_bytes()
    assert slides[1].shapes[2].image.blob == (tmp_path/"old.png").read_bytes()
    with ZipFile(source) as a, ZipFile(out) as b:
        assert b.read("ppt/media/image1.png")==a.read("ppt/media/image1.png")
        assert len(b.namelist())==len(set(b.namelist()))


@pytest.mark.parametrize("operation",[
    {"name":"missing","text":"x"}, {"name":"detail","expected":"stale","text":"x"},
    {"name":"detail","text":"长"*40}, {"name":"detail","style":{"size_pt":300}},
    {"name":"data","row":1,"text":"bad"}, {"name":"data","column":0,"align":"left"},
    {"name":"data","row":2,"column":2,"text":"long"*60}, {"name":"labels","style":{"bold":True}},
    {"name":"detail","style":{"color":"red"}}, {"name":"detail","match":"no hit","text":"x"}])
def test_rejected_plans_are_atomic(source,tmp_path,operation):
    output=tmp_path/"bad.pptx"
    old=source.read_bytes()
    with pytest.raises(ValueError):
        apply_edits(source,{"edits":[{"slide":2,"name":"detail","text":"first"},{"slide":1,**operation}]},output)
    assert not output.exists() and source.read_bytes()==old


def test_merged_cell_and_ambiguous_shapes(source,tmp_path):
    deck=Presentation(source)
    slide=deck.slides[0]
    slide.shapes.add_textbox(0,0,100,100).name="detail"
    slide.shapes[1].table.cell(1,0).merge(slide.shapes[1].table.cell(1,1))
    deck.save(source)
    with pytest.raises(ValueError,match="matched 2"):
        apply_edits(source,{"edits":[{"slide":1,"name":"detail","text":"x"}]})
    with pytest.raises(ValueError,match="merged"):
        apply_edits(source,{"edits":[{"slide":1,"name":"data","row":2,"column":2,"text":"x"}]})


def test_partial_preview_receipt_excludes_unverified_pngs(source,tmp_path):
    import subprocess
    out=tmp_path/"render"
    out.mkdir()
    (out/"slide_001.png").write_bytes(b"old")
    (out/"slide_002.png").write_bytes(b"stale")
    def render(command,**kwargs):
        path=command[command.index("-OutputDir")+1]
        from pathlib import Path
        (Path(path)/"slide_002.png").write_bytes(b"rendered")
        return subprocess.CompletedProcess(command,0)
    opts=dict(renderer_backend="powerpoint",powerpoint_executable="powerpoint",powershell_executable="powershell",slides=[2])
    report=render_pptx_to_png(source,out,runner=render,**opts)
    assert report["files"]==["slide_002.png"] and len(report["render_identities"])==1
    assert (out/"slide_001.png").read_bytes()==b"old"
    assert json.loads((out/"render_receipt.json").read_text(encoding="utf8"))["rendered_slides"]==[2]
    from scripts.academic_native_gate import review_status
    review={"status":"pass","reviewer":"human","pptx_sha256":report["pptx_identity"]["sha256"],"reviewed_slides":[1]}
    assert review_status(source,out/"render_receipt.json",review,"available")["status"]=="needs_visual_review"
    with pytest.raises(RuntimeError):
        render_pptx_to_png(source,out,runner=lambda *a,**kw:subprocess.CompletedProcess([],0),**opts)
    assert (out/"slide_002.png").read_bytes()==b"rendered"
