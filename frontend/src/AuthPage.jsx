import { useState } from "react";
import {
  ArrowDownLeft,
  ArrowUpRight,
  CheckCircle2,
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  ShieldCheck,
  Wallet,
} from "lucide-react";

export default function AuthPage({ onAuthenticate }) {
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError("");
    if (mode === "register" && password !== confirmation) {
      setError("Пароли не совпадают.");
      return;
    }
    setBusy(true);
    try {
      await onAuthenticate(mode, {
        name: name.trim(),
        email: email.trim(),
        password,
      });
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-layout">
      <div className="auth-story">
        <div className="auth-brand">
          <span className="auth-brand-icon">
            <Wallet size={23} />
          </span>{" "}
          balance<span>.</span>
        </div>
        <div className="auth-story-content">
          <div className="auth-kicker">ЛИЧНЫЕ ФИНАНСЫ БЕЗ ЛИШНЕГО</div>
          <h1>Понимайте, куда уходят деньги. Планируйте то, что важно.</h1>
          <p>
            Доходы, расходы и актуальный остаток — в одном спокойном и понятном
            пространстве.
          </p>
          <div className="auth-preview">
            <div className="preview-top">
              <span>МОЙ БЮДЖЕТ</span>
              <span className="preview-dots">•••</span>
            </div>
            <div className="preview-label">Ваш текущий баланс</div>
            <div className="preview-amount">67 850 ₽</div>
            <div className="preview-rows">
              <span>
                <i className="preview-income">
                  <ArrowDownLeft size={16} />
                </i>
                <small>Доходы</small>
                <strong>+ 95 000 ₽</strong>
              </span>
              <span>
                <i className="preview-expense">
                  <ArrowUpRight size={16} />
                </i>
                <small>Расходы</small>
                <strong>− 27 150 ₽</strong>
              </span>
            </div>
          </div>
        </div>
        <div className="auth-story-foot">
          <ShieldCheck size={17} /> Ваши записи доступны только вам
        </div>
      </div>
      <div className="auth-main">
        <div className="auth-form-wrap">
          <div className="auth-mobile-brand">
            <Wallet size={21} /> balance<span>.</span>
          </div>
          <div className="auth-icon">
            <LockKeyhole size={23} />
          </div>
          <h2>{mode === "login" ? "С возвращением!" : "Создайте аккаунт"}</h2>
          <p>
            {mode === "login"
              ? "Войдите, чтобы продолжить вести свой бюджет."
              : "Начните управлять финансами уже сегодня."}
          </p>
          <div className="auth-switch">
            <button
              type="button"
              className={mode === "login" ? "selected" : ""}
              onClick={() => {
                setMode("login");
                setError("");
              }}
            >
              Вход
            </button>
            <button
              type="button"
              className={mode === "register" ? "selected" : ""}
              onClick={() => {
                setMode("register");
                setError("");
              }}
            >
              Регистрация
            </button>
          </div>
          <form className="auth-form" onSubmit={submit}>
            {mode === "register" && (
              <label>
                Ваше имя
                <input
                  autoComplete="name"
                  required
                  maxLength="60"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Как к вам обращаться"
                />
              </label>
            )}
            <label>
              Электронная почта
              <div className="auth-input-icon">
                <Mail size={18} />
                <input
                  autoComplete="email"
                  type="email"
                  required
                  maxLength="150"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                />
              </div>
            </label>
            <label>
              Пароль
              <div className="auth-input-icon">
                <LockKeyhole size={18} />
                <input
                  autoComplete={
                    mode === "register" ? "new-password" : "current-password"
                  }
                  type={showPassword ? "text" : "password"}
                  required
                  minLength={mode === "register" ? 6 : undefined}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={
                    mode === "register"
                      ? "Не менее 6 символов"
                      : "Введите пароль"
                  }
                />
                <button
                  type="button"
                  className="password-toggle"
                  aria-label={
                    showPassword ? "Скрыть пароль" : "Показать пароль"
                  }
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </label>
            {mode === "register" && (
              <label>
                Повторите пароль
                <input
                  autoComplete="new-password"
                  type="password"
                  required
                  minLength="6"
                  value={confirmation}
                  onChange={(e) => setConfirmation(e.target.value)}
                  placeholder="Повторите пароль"
                />
              </label>
            )}
            {error && (
              <div className="auth-error" role="alert">
                {error}
              </div>
            )}
            <button className="auth-submit" disabled={busy}>
              {busy
                ? "Подождите…"
                : mode === "login"
                  ? "Войти в аккаунт"
                  : "Создать аккаунт"}{" "}
              <span>→</span>
            </button>
          </form>
          <div className="auth-footnote">
            <CheckCircle2 size={16} /> Данные сохраняются на этом компьютере
          </div>
        </div>
      </div>
    </div>
  );
}
