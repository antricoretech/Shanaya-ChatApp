# Admin Content Audit

| Source | Origin | Live / Draft (Local DB) | Admin Editable | User Visibility | Identity Consistency |
|---|---|---|---|---|---|
| `seo_page_configs` (`6` rows) | PostgreSQL | Live (`global`, `home`, `chat`, `discover`, `moments`, `membership`) | Yes (`/admin/seo`) | Page `<title>`, `<meta>`, OG | Consistent (`Shanaya Mehra`, `South Delhi`, `luxury resort wear`) |
| `email_templates` (`8` rows) | PostgreSQL | Active (`register_otp`, `welcome`, `password_reset_otp`, etc.) | Yes (`/admin/email`) | Transactional emails | Consistent (`Shanaya`) |
| `promotional_offers` (`1` row) | PostgreSQL | `draft` (`15 Days of Free Access`) | Yes (`/admin/offerwall`) | `/offers` when published | Consistent; draft only |
| `monetization_campaigns` (`1` row) | PostgreSQL | `draft` (`Shanaya Launch Week — 7 Days Free`) | Yes (`/admin/monetization`) | Banner when active | Consistent; draft only |
| `catalog_media` (`15` rows) | PostgreSQL | Published/Scheduled | Yes (`/admin/moments`) | `/moments`, `/home` | Consistent |
| `_build_cloud_system_prompt` | Code (`runner.py`) | Active (`cloud_api`) | Code-controlled | LLM system prompt | Fixed (`IDENT-001` & `IDENT-002`) |
