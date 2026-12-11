import io

from PIL import Image

from conftest import menu_item


def _png(color=(200, 80, 20), size=(2400, 1600)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    buf.seek(0)
    return buf


def test_upload_dish_photo(client, auth, tmp_path, app):
    app.config["UPLOAD_DIR"] = str(tmp_path / "up")
    item = menu_item(client, "Chicken Biryani")
    res = client.post(f"/api/menu/{item['id']}/photo", headers=auth("manager"),
                      data={"photo": (_png(), "biryani.png")}, content_type="multipart/form-data")
    assert res.status_code == 200, res.json
    url = res.json["image_url"]
    assert url.startswith("/uploads/") and url.endswith(".jpg")
    img = client.get(url)
    assert img.status_code == 200 and img.mimetype == "image/jpeg"
    assert max(Image.open(io.BytesIO(img.data)).size) == 1600  # resized for the web
    assert menu_item(client, "Chicken Biryani")["image_url"] == url


def test_upload_rejects_non_images_and_staff(client, auth, tmp_path, app):
    app.config["UPLOAD_DIR"] = str(tmp_path / "up")
    item = menu_item(client, "Roti")
    bad = client.post(f"/api/menu/{item['id']}/photo", headers=auth("manager"),
                      data={"photo": (io.BytesIO(b"<script>alert(1)</script>"), "x.jpg")}, content_type="multipart/form-data")
    assert bad.status_code == 422
    denied = client.post(f"/api/menu/{item['id']}/photo", headers=auth("waiter"),
                         data={"photo": (_png(), "a.png")}, content_type="multipart/form-data")
    assert denied.status_code == 403


def test_site_photo_override_and_reset(client, auth, tmp_path, app):
    app.config["UPLOAD_DIR"] = str(tmp_path / "up")
    res = client.post("/api/site-photos/gallery0", headers=auth("admin"),
                      data={"photo": (_png(size=(800, 600)), "g.png")}, content_type="multipart/form-data")
    assert res.status_code == 200
    site = client.get("/api/site").json
    assert site["gallery"][0]["src"] == res.json["url"] and site["gallery"][0]["custom"] is True
    assert client.delete("/api/site-photos/gallery0", headers=auth("admin")).status_code == 200
    assert client.get("/api/site").json["gallery"][0]["src"].startswith("https://commons.wikimedia.org/")
    assert client.post("/api/site-photos/evil", headers=auth("admin")).status_code == 404


def test_premium_site_photo_slots(client):
    site = client.get("/api/site").get_json()
    for slot in ("hero", "story", "chef", "spices", "reserve"):
        assert site["photos"][slot].startswith("https://"), slot
    assert len(set(site["photos"].values())) == len(site["photos"])
    assert "width=1920" in site["photos"]["hero"]
