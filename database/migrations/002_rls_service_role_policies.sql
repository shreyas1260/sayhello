-- Explicit service_role-only RLS policies for all Say Hello tables.
-- Keeps anon and authenticated roles completely denied while satisfying Supabase security lints.

CREATE POLICY "service_role_all_users" ON public.users FOR ALL TO service_role USING (true) WITH CHECK (true);
CREATE POLICY "service_role_all_user_preferences" ON public.user_preferences FOR ALL TO service_role USING (true) WITH CHECK (true);
CREATE POLICY "service_role_all_waiting_queue" ON public.waiting_queue FOR ALL TO service_role USING (true) WITH CHECK (true);
CREATE POLICY "service_role_all_chat_sessions" ON public.chat_sessions FOR ALL TO service_role USING (true) WITH CHECK (true);
CREATE POLICY "service_role_all_blocked_users" ON public.blocked_users FOR ALL TO service_role USING (true) WITH CHECK (true);
CREATE POLICY "service_role_all_reports" ON public.reports FOR ALL TO service_role USING (true) WITH CHECK (true);
CREATE POLICY "service_role_all_moderation_actions" ON public.moderation_actions FOR ALL TO service_role USING (true) WITH CHECK (true);
CREATE POLICY "service_role_all_bot_statistics" ON public.bot_statistics FOR ALL TO service_role USING (true) WITH CHECK (true);
CREATE POLICY "service_role_all_bot_settings" ON public.bot_settings FOR ALL TO service_role USING (true) WITH CHECK (true);
