from app.api.audio import AlbumEdit, audio_routers

router, admin = audio_routers("music", "音乐", AlbumEdit)
