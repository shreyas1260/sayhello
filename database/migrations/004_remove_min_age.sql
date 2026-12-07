-- Remove 18+ minimum age restriction on users.age
ALTER TABLE users DROP CONSTRAINT IF EXISTS users_age_check;
ALTER TABLE users ADD CONSTRAINT users_age_check CHECK (age IS NULL OR (age >= 1 AND age <= 120));
