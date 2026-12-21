"""Tests du script de fusion : 3 formats de dossiers, synonymes, polygones, plafond, test mis de côté."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import merge_datasets as m  # noqa: E402


def img(p: Path):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\xff\xd8\xff" + bytes(50))


def label(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def make_split_yolo(root: Path):
    ds = root / "ppe"
    (ds / "data.yaml").parent.mkdir(parents=True)
    (ds / "data.yaml").write_text("names: ['Hardhat', 'Mask', 'NO-Hardhat', 'Person']\n")
    img(ds / "train/images/a.jpg"); label(ds / "train/labels/a.txt", "0 .5 .5 .2 .2\n1 .1 .1 .1 .1\n3 .5 .5 .4 .8\n")
    img(ds / "valid/images/b.jpg"); label(ds / "valid/labels/b.txt", "2 .4 .4 .1 .1\n")
    img(ds / "test/images/c.jpg"); label(ds / "test/labels/c.txt", "0 .1 .1 .5 .1 .5 .4 .1 .4\n")  # polygone
    return ds


def make_flat_yolo(root: Path):
    ds = root / "fire"
    (ds / "data.yaml").parent.mkdir(parents=True)
    (ds / "data.yaml").write_text("names:\n  0: flame\n  1: smoke\n")
    for i in range(20):
        img(ds / f"images/train/f{i}.jpg"); label(ds / f"labels/train/f{i}.txt", "0 .5 .5 .2 .2\n1 .3 .3 .1 .1\n")
    img(ds / "images/val/v.jpg"); label(ds / "labels/val/v.txt", "1 .5 .5 .2 .2\n")
    img(ds / "images/test/t.jpg"); label(ds / "labels/test/t.txt", "0 .5 .5 .2 .2\n")
    return ds


def make_coco(root: Path, n_train=10):
    ds = root / "hardhat"
    for split, n in [("train", n_train), ("valid", 2), ("test", 2)]:
        d = ds / split
        d.mkdir(parents=True)
        images, anns = [], []
        for i in range(n):
            img(d / f"{split}{i}.jpg")
            images.append({"id": i, "file_name": f"{split}{i}.jpg", "width": 200, "height": 100})
            anns.append({"id": i, "image_id": i, "category_id": 1 + (i % 2), "bbox": [20, 10, 40, 20]})
        coco = {"categories": [{"id": 0, "name": "workers"}, {"id": 1, "name": "hardhat"}, {"id": 2, "name": "no-hardhat"}],
                "images": images, "annotations": anns}
        (d / "_annotations.coco.json").write_text(json.dumps(coco))
    return ds


def read_labels(out: Path, split: str):
    return {p.stem: p.read_text().split("\n")[:-1] for p in (out / "labels" / split).glob("*.txt")}


def test_three_layouts_merge_into_safelens_classes(tmp_path):
    srcs = [make_split_yolo(tmp_path), make_flat_yolo(tmp_path), make_coco(tmp_path)]
    out = tmp_path / "merged"
    stats = m.merge(srcs, out, test_ratio=0.1, max_negatives=0)

    kept = {r["dataset"]: r["kept"] for r in stats["sources"]}
    assert kept["ppe"] == {"Hardhat": "helmet", "NO-Hardhat": "no_helmet", "Person": "person"}
    assert kept["fire"] == {"flame": "fire", "smoke": "smoke"}
    assert kept["hardhat"] == {"hardhat": "helmet", "no-hardhat": "no_helmet"}
    assert {r["dataset"]: r["dropped"] for r in stats["sources"]}["ppe"] == ["Mask"]

    train = read_labels(out, "train")
    assert sorted(train["ppe__a"]) == ["0 0.500000 0.500000 0.400000 0.800000", "1 0.500000 0.500000 0.200000 0.200000"]
    # COCO : x 20..60 / 200, y 10..30 / 100 -> centre (0.2, 0.2), taille (0.2, 0.2)
    assert train["hardhat__train0"] == ["1 0.200000 0.200000 0.200000 0.200000"]  # hardhat -> helmet (1)
    assert train["hardhat__train1"][0].startswith("2 ")                              # no-hardhat -> no_helmet (2)
    assert read_labels(out, "test")["ppe__c"] == ["1 0.300000 0.250000 0.400000 0.300000"]  # polygone -> boîte
    assert (out / "data.yaml").exists()
    assert stats["images"]["val"] == 1 + 1 + 2


def test_cap_keeps_a_stable_subset_of_train_only(tmp_path):
    src = make_coco(tmp_path, n_train=30)
    a = m.merge([src], tmp_path / "a", 0.1, 0, caps={"hardhat": 7})
    b = m.merge([src], tmp_path / "b", 0.1, 0, caps={"hardhat": 7})
    assert a["images"]["train"] == 7 and a["images"]["val"] == 2 and a["images"]["test"] == 2
    assert sorted(p.name for p in (tmp_path / "a/images/train").iterdir()) == sorted(p.name for p in (tmp_path / "b/images/train").iterdir())


def test_hold_out_test_when_a_dataset_has_none(tmp_path):
    ds = make_flat_yolo(tmp_path)
    for p in list((ds / "images/test").iterdir()) + list((ds / "labels/test").iterdir()):
        p.unlink()
    (ds / "images/test").rmdir(); (ds / "labels/test").rmdir()
    stats = m.merge([ds], tmp_path / "o", test_ratio=0.3, max_negatives=0)
    assert stats["images"]["test"] > 0
    assert stats["images"]["train"] + stats["images"]["test"] == 20


def test_unknown_folder_is_skipped(tmp_path, capsys):
    (tmp_path / "junk").mkdir()
    (tmp_path / "junk/readme.md").write_text("x")
    stats = m.merge([tmp_path / "junk", make_flat_yolo(tmp_path)], tmp_path / "o", 0.1, 0)
    assert [r["dataset"] for r in stats["sources"]] == ["fire"]
    assert "format non reconnu" in capsys.readouterr().err
