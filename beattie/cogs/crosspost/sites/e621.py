from __future__ import annotations

import re
from base64 import b64encode
from typing import TYPE_CHECKING, TypedDict

import toml

from beattie.utils.etc import translate_bbcode

from .site import Site

if TYPE_CHECKING:
    from ..cog import Crosspost
    from ..context import CrosspostContext
    from ..queue import FragmentQueue

    class Config(TypedDict):
        user: str
        api_key: str

    class Files(TypedDict):
        original: File

    class File(TypedDict):
        url: str

    class Tags(TypedDict):
        artist: list[str]

    class Post(TypedDict):
        files: Files
        tags: Tags

    Posts = list[Post]

    class Pool(TypedDict):
        post_ids: list[int]


class E621(Site):
    name = "e621"
    pattern = re.compile(
        r"(https?://(?:www\.)?e621\.net/p(?:(?:ost|ool)(?:s|/show))?/([0-9a-v]+))",
    )

    headers: dict[str, str]

    def __init__(self, cog: Crosspost):
        super().__init__(cog)

        try:
            with open("config/crosspost/e621.toml") as fp:
                data: Config = toml.load(fp)  # pyright: ignore[reportAssignmentType]
        except FileNotFoundError:
            self.headers = {}
        else:
            key = data["api_key"]
            user = data["user"]
            auth_slug = b64encode(f"{user}:{key}".encode()).decode()
            self.headers = {"Authorization": f"Basic {auth_slug}"}

    async def handler(
        self,
        _ctx: CrosspostContext,
        queue: FragmentQueue,
        link: str,
        item_id: str,
    ):
        if not item_id.isnumeric():
            item_id = f"{int(item_id, 32)}"

        if "pool" in link:
            queue.link = f"https://e621.net/pools/{item_id}"
            async with self.cog.get(
                "https://e621.net/posts.json",
                headers=self.headers,
                params={"tags": f"pool:{item_id}", "mode": "extended"},
            ) as resp:
                posts: Posts = resp.json()[::-1]
            first = posts[0]
            rest = posts[1:]
        else:
            queue.link = f"https://e621.net/posts/{item_id}"
            async with self.cog.get(
                f"https://e621.net/posts/{item_id}.json",
                headers=self.headers,
                params={"mode": "extended"},
            ) as resp:
                first: Post = resp.json()
            rest = []

        queue.author = " ".join(sorted(first["tags"]["artist"]))

        queue.push_file(first["files"]["original"]["url"])

        for post in rest:
            queue.push_file(post["files"]["original"]["url"])

        if text := first.get("description"):
            queue.push_text(translate_bbcode(text))

        if sources := first.get("sources"):
            queue.push_text(sources[-1], quote=False, force=True)
