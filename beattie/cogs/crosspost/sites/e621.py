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


class E621(Site):
    name = "e621"
    pattern = re.compile(
        r"https?://(?:www\.)?e621\.net/p(?:ost(?:s|/show))?/([0-9a-v]+)",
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

    async def handler(self, _ctx: CrosspostContext, queue: FragmentQueue, post_id: str):
        if not post_id.isnumeric():
            post_id = f"{int(post_id, 32)}"
        params = {"mode": "extended"}
        api_url = f"https://e621.net/posts/{post_id}.json"
        async with self.cog.get(api_url, params=params, headers=self.headers) as resp:
            post: Post = resp.json()

        queue.author = " ".join(sorted(post["tags"]["artist"]))

        queue.link = f"https://e621.net/posts/{post_id}"

        queue.push_file(post["files"]["original"]["url"])

        if text := post.get("description"):
            queue.push_text(translate_bbcode(text))

        if sources := post.get("sources"):
            queue.push_text(sources[-1], quote=False, force=True)
