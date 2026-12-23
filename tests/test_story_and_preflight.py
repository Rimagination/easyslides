import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from PIL import Image

from scripts.clarification_gate import (amend_clarification_request, answer_clarification_request, build_clarification_request,
                                        next_clarification_question)
from scripts.deck_execution_lock import build_deck_execution_lock, validate_deck_execution_lock
from scripts.image_reconstruction_pipeline import init_project
from scripts.open_body import render_open_body
from scripts.semantic_template_renderer import render_deck, SemanticTemplateError
from scripts.story_review import story_review
from scripts.svg_to_pptx.drawingml_converter import convert_svg_to_slide_shapes

TEMPLATE = Path(__file__).resolve().parents[1] / "templates/layouts/academic_general"
CANVAS = dict(x=45,y=100,width=1000,height=500)


def request(policy="restructure"):
    return build_clarification_request("new_deck",story=True,known={
        "audience":"peers","purpose":"project_report","story_policy":policy,"page_budget":"standard",
        "canvas_format":"16:9","production_scheme":"image_full_rebuild","reconstruction_mode":"preserve_complex_images",
        "takeaway":"批准试点","visual_style":"custom_design"})


def test_story_leads_to_one_direction_and_locks_brief(tmp_path):
    req = request()
    assert next_clarification_question(req)["field"]=="strongest_objection"
    req = answer_clarification_request(req,{"strongest_objection":"成本尚不明确"})
    assert next_clarification_question(req)["field"]=="story_direction"
    req = answer_clarification_request(req,{"story_direction":"先用试点成本界定问题"})
    assert req["status"]=="confirmed"
    revised=amend_clarification_request(req,{"strongest_objection":"交付周期过长"})
    assert next_clarification_question(revised)["field"]=="story_direction"
    assert "story_direction" not in revised["decisions"]
    assert request("source_order")["status"]=="confirmed"
    plan = dict(decisions=req["decisions"].copy(),slides=[
        dict(page="P01",role="content",action_title="试点规模",claim="仅讨论概念",concept_only=True)])
    lock=build_deck_execution_lock(plan)
    (tmp_path/"clarification_request.json").write_text(json.dumps(req),encoding="utf8")
    (tmp_path/"deck_plan.json").write_text(json.dumps(plan),encoding="utf8")
    img=tmp_path/"source.png"
    Image.new("RGB",(160,90),"blue").save(img)
    with pytest.raises(ValueError, match="one approved image"):
        init_project(tmp_path,[img,img],production_scheme="image_full_rebuild",reconstruction_mode="preserve_complex_images")
    init_project(tmp_path,[img],production_scheme="image_full_rebuild",reconstruction_mode="preserve_complex_images")
    run=json.loads((tmp_path/"image_reconstruction_run.json").read_text(encoding="utf8"))
    assert run["story_identity"]["plan"]["sha256"]
    plan["slides"][0].update(evidence_sources=[{"source_id":"missing"}])
    assert "STORY-SOURCE" in {issue["code"] for issue in story_review(plan,request=req)["issues"]}
    plan["source_map"] = [{"id":"missing"}]
    assert story_review(plan,request=req)["status"] == "pass"
    (tmp_path/"deck_plan.json").write_text(json.dumps(plan),encoding="utf8")
    with pytest.raises(ValueError, match="story and plan are locked"):
        init_project(tmp_path,[img],production_scheme="image_full_rebuild",reconstruction_mode="preserve_complex_images",overwrite_analysis=True)
    plan["decisions"]["story_direction"]="擅改方向"
    assert validate_deck_execution_lock(plan,lock)["status"]=="fail"
    assert story_review(plan,request=req)["status"]=="fail"


def test_story_finds_forward_reference_mirrors_and_alternation():
    rows=[dict(page=f"P{i:02d}",action_title=f"判断{i}",claim="说明",concept_only=True,
               composition=dict(kind="figure_analysis",placement=placement))
          for i,placement in enumerate(["left","above","right","above","left"],1)]
    rows[0]["depends_on"]=["P05"]
    report=story_review(dict(slides=rows))
    assert {"STORY-ORDER","STORY-REPEATED-LAYOUT","STORY-ALTERNATING"} <= {i["code"] for i in report["issues"]}
    for row in rows:
        row.update(comparison_group="common-scale",depends_on=[])
    assert not story_review(dict(slides=rows))["issues"]


def test_flow_reserves_later_fixed_sibling_and_checks_rounded_frame():
    label=dict(id="label",kind="text",text="示例",box=[.1,.1,.4,.1],inside="card",placement="down",gap=10)
    fixed=dict(id="fixed",kind="text",text="已有标题",box=[.1,.1,.4,.1])
    rect=dict(id="card",kind="rect",box=[.07,.05,.5,.5],radius=20)
    composition={"elements":[label,rect,fixed]}
    nodes=render_open_body(composition,CANVAS,str)
    assert nodes[0].get("rx")=="20.0"
    assert float(nodes[1].get("data-pptx-box-y"))==210
    assert float(nodes[2].get("data-pptx-box-y"))==150
    assert label["box"]==[.1,.1,.4,.1]
    label.update(text="很长"*100)
    with pytest.raises(ValueError,match="locked"):
        render_open_body(composition,CANVAS,str)
    label.update(text="短",placement="fixed",box=[.1,.3,.7,.1])
    with pytest.raises(ValueError,match="padding"):
        render_open_body(composition,CANVAS,str)


def test_table_reallocates_width_before_native_export():
    table=dict(kind="table",id="observations",box=[0,0,.55,.2],
               headers=["项目说明","值"],rows=[["这段说明需要十二个汉字长度","94"]])
    node=render_open_body({"elements":[table]},CANVAS,str)[0]
    widths=list(map(float,node.get("data-pptx-table-col-widths").split()))
    assert widths[0]>widths[1] and sum(widths)==pytest.approx(550)
    assert sum(map(float,node.get("data-pptx-table-row-heights").split()))<=100
    assert any(n.get('text-anchor')=='end' for n in node.iter())


def test_large_numeric_label_reserves_its_actual_height():
    stat = dict(id="stat",kind="text",box=[0,0,.5,.1],placement="down",text="80%",size_px=80)
    node = render_open_body({"elements":[stat]},CANVAS,str)[0]
    assert float(node.get("font-size")) == 80
    assert float(node.get("data-pptx-box-h")) == pytest.approx(104)
    stat["placement"] = "fixed"
    with pytest.raises(ValueError,match="capacity"):
        render_open_body({"elements":[stat]},CANVAS,str)


def test_local_layers_remain_distinct_native_pictures(tmp_path):
    layers=[]
    for i,alpha in enumerate([255,120]):
        img=tmp_path/f"layer{i}.png"
        Image.new("RGBA",(120,80),(60,110,200,alpha)).save(img)
        layers.append(dict(id=f"layer{i}",kind="image",path=img.name,box=[0,0,.5,.9],background=True,
                           source_id="illustration",layer_stack="device"))
    slide=dict(role="content",composition=dict(kind="open_body",elements=layers),
               slot_payload=dict(PAGE_TITLE="装置",KEY_MESSAGE="示意",CHAPTER_LABEL="构想"))
    path=tmp_path/"deck_plan.json"
    path.write_text(json.dumps(dict(slides=[slide],decisions={"theme_palette":"#126855"})),encoding="utf8")
    out=tmp_path/"svg_output"
    report=render_deck(TEMPLATE,path,out)
    assert report["theme_palette"]["id"]=="#126855"
    assert len(report["assignments"][0]["layers"])==2
    xml,*_=convert_svg_to_slide_shapes(next(out.glob("*.svg")))
    root=ET.fromstring(xml)
    ns = {"p":"http://schemas.openxmlformats.org/presentationml/2006/main"}
    pics = root.findall(".//p:pic/p:nvPicPr/p:cNvPr", ns)
    assert [p.get("name") for p in pics if p.get("name").startswith("body-")] == ["body-layer0","body-layer1"]
    Image.new("RGB",(120,80),"red").save(tmp_path/"layer1.png")
    with pytest.raises(SemanticTemplateError,match="opaque"):
        render_deck(TEMPLATE,path,out)
