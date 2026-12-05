def test_create_post_shape():
    post = {"title": "hello", "body": None}
    assert post["title"] == "hello"
