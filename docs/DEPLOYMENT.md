# Free Deployment Options & Limitations

- **Supabase Free Tier:** Database schema is already deployed to `drogteaxxxbosvnowcrt` (`ap-northeast-1`). Add your Supabase Postgres `DATABASE_URL` in `.env` when running in production.
- **Hosting (₹0):**
  - **Local Windows:** Works reliably with long polling (`python main.py`) and `/health` on `127.0.0.1:8080`.
  - **Render / Railway / Oracle Cloud Always Free:** Render's free web service sleeps after inactivity (not ideal for long-polling bots without an external uptime ping or paid background worker); Oracle Cloud Always Free ARM/AMD VMs support persistent workers if eligible in your region.
- **Limitation:** No permanent free cloud worker is guaranteed; local Windows execution is verified and ready.
