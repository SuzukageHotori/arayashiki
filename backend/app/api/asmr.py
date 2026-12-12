from app.api.audio import AsmrEdit, audio_routers

router, admin = audio_routers("asmr", "ASMR", AsmrEdit)
