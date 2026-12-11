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
    assert client.get("/api/site").json["gallery"][0]["src"].startswith("/photos/")
    assert client.post("/api/site-photos/evil", headers=auth("admin")).status_code == 404


def test_premium_site_photo_slots(client):
    site = client.get("/api/site").get_json()
    for slot in ("hero", "story", "chef", "spices", "reserve"):
        assert site["photos"][slot].startswith("/photos/"), slot
    assert len(set(site["photos"].values())) == len(site["photos"])
    assert "/photos/1920/" in site["photos"]["hero"]


def test_self_hosted_photo_cache(app, client, tmp_path):
    import io
    from PIL import Image
    from app.images import DISH_PHOTOS, photo_url
    calls = []

    def fake_fetch(filename, width):
        calls.append((filename, width))
        buf = io.BytesIO(); Image.new("RGB", (2400, 1600), (180, 90, 30)).save(buf, "JPEG"); return buf.getvalue()

    app.config["PHOTO_FETCHER"] = fake_fetch
    app.config["PHOTO_CACHE_DIR"] = str(tmp_path)
    url = photo_url(DISH_PHOTOS["Chicken Karahi"], 1280)
    assert url.startswith("/photos/1280/")
    r1 = client.get(url)
    assert r1.status_code == 200 and r1.mimetype == "image/jpeg"
    assert Image.open(io.BytesIO(r1.data)).width == 1280
    assert "immutable" in r1.headers["Cache-Control"]
    assert client.get(url).status_code == 200
    assert len(calls) == 1  # second request served from disk
    # only known photos and standard widths are allowed (no open proxy)
    assert client.get("/photos/1280/Some_random_file.jpg").status_code == 404
    assert client.get(url.replace("/1280/", "/777/")).status_code == 404


def test_photo_download_failure_falls_back(app, client, tmp_path):
    from app.images import DISH_PHOTOS, photo_url

    def broken(filename, width):
        raise OSError("network down")
    app.config["PHOTO_FETCHER"] = broken
    app.config["PHOTO_CACHE_DIR"] = str(tmp_path)
    assert client.get(photo_url(DISH_PHOTOS["Kheer"])).status_code == 404


def test_small_photo_sizes_are_made_locally(app, client, tmp_path):
    import io
    from PIL import Image
    from app.images import DISH_PHOTOS, photo_url
    calls = []

    def fake_fetch(filename, width):
        calls.append(width)
        buf = io.BytesIO(); Image.new("RGB", (1600, 1200), (90, 60, 30)).save(buf, "JPEG"); return buf.getvalue()

    app.config["PHOTO_FETCHER"] = fake_fetch
    app.config["PHOTO_CACHE_DIR"] = str(tmp_path)
    url = photo_url(DISH_PHOTOS["Raita"], 1280)
    for w in (500, 960, 1280):
        r = client.get(url.replace("/1280/", f"/{w}/"))
        assert r.status_code == 200 and Image.open(io.BytesIO(r.data)).width == w
    assert calls == [1280]  # only one download; 500 and 960 were resized from it
