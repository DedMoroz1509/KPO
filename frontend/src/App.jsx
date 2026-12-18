import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowDownLeft,
  ArrowLeftRight,
  ArrowUpRight,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  LayoutDashboard,
  LogOut,
  Menu,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Settings2,
  SlidersHorizontal,
  Trash2,
  Wallet,
  X,
} from "lucide-react";
import AuthPage from "./AuthPage.jsx";

const rub = (value) =>
  new Intl.NumberFormat("ru-RU", {
    style: "currency",
    currency: "RUB",
    maximumFractionDigits: 2,
  }).format(Number(value || 0));
const fmtDate = (value) =>
  new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "short" }).format(
    new Date(`${value}T12:00:00`),
  );
const monthName = (value) =>
  new Intl.DateTimeFormat("ru-RU", { month: "long", year: "numeric" }).format(
    new Date(`${value}-01T12:00:00`),
  );
const currentMonth = () => new Date().toLocaleDateString("sv-SE").slice(0, 7);
const today = () => new Date().toLocaleDateString("sv-SE");
let csrfToken = "";

async function api(path, options = {}) {
  const response = await fetch(`/api/${path}`, {
    ...options,
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}),
      ...options.headers,
    },
  });
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new Error(
      `Сервер вернул неожиданный ответ (${response.status}). Проверьте, что Django запущен, затем обновите страницу.`,
    );
  }
  const result = await response.json();
  if (!response.ok)
    throw new Error(result.error || "Не удалось выполнить запрос");
  if (path === "bootstrap/") csrfToken = result.csrf_token || "";
  return result;
}

function IconBadge({ kind, color }) {
  return (
    <span className="icon-badge" style={{ "--badge-color": color }}>
      <span>
        {kind === "income" ? (
          <ArrowDownLeft size={17} />
        ) : (
          <ArrowUpRight size={17} />
        )}
      </span>
    </span>
  );
}

function MonthControl({ month, setMonth }) {
  const change = (delta) => {
    const [y, m] = month.split("-").map(Number);
    const d = new Date(y, m - 1 + delta, 1);
    setMonth(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`);
  };
  return (
    <div className="month-control">
      <button aria-label="Предыдущий месяц" onClick={() => change(-1)}>
        <ChevronLeft size={18} />
      </button>
      <span>
        <CalendarDays size={16} />
        {monthName(month)}
      </span>
      <button aria-label="Следующий месяц" onClick={() => change(1)}>
        <ChevronRight size={18} />
      </button>
    </div>
  );
}

function StatCard({ title, value, icon: Icon, tone, note }) {
  return (
    <div className={`stat-card ${tone}`}>
      <div className="stat-top">
        <span>{title}</span>
        <span className="stat-icon">
          <Icon size={20} />
        </span>
      </div>
      <strong>{rub(value)}</strong>
      <small>{note}</small>
    </div>
  );
}

function Modal({ title, onClose, children }) {
  return (
    <div
      className="modal-backdrop"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <section
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="modal-head">
          <h2>{title}</h2>
          <button
            className="icon-button"
            onClick={onClose}
            aria-label="Закрыть"
          >
            <X size={20} />
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(undefined);
  useEffect(() => {
    api("bootstrap/")
      .then(() => api("auth/me/"))
      .then((result) => setUser(result.user))
      .catch(() => setUser(null));
  }, []);
  const authenticate = async (mode, values) => {
    await api("bootstrap/");
    const result = await api(
      `auth/${mode === "register" ? "register" : "login"}/`,
      { method: "POST", body: JSON.stringify(values) },
    );
    await api("bootstrap/");
    setUser(result.user);
  };
  const signOut = async () => {
    await api("auth/logout/", { method: "POST" });
    setUser(null);
  };
  if (user === undefined)
    return (
      <div className="app-loading">
        <Wallet size={28} /> Загружаем ваш бюджет…
      </div>
    );
  if (!user) return <AuthPage onAuthenticate={authenticate} />;
  return <BudgetApp user={user} onUserChange={setUser} onLogout={signOut} />;
}

function BudgetApp({ user, onUserChange, onLogout }) {
  const [month, setMonth] = useState(currentMonth);
  const [page, setPage] = useState("dashboard");
  const [categories, setCategories] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState(null);
  const [filter, setFilter] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [search, setSearch] = useState("");
  const [mobileNav, setMobileNav] = useState(false);
  const [form, setForm] = useState({
    kind: "expense",
    category_id: "",
    amount: "",
    occurred_on: today(),
    note: "",
  });
  const [categoryForm, setCategoryForm] = useState({
    name: "",
    kind: "expense",
    color: "#8B7EF5",
  });
  const [editingCategoryId, setEditingCategoryId] = useState(null);
  const [budgetAmount, setBudgetAmount] = useState("");
  const [profileForm, setProfileForm] = useState({
    name: user.name,
    email: user.email,
  });
  const [profileSaved, setProfileSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const [c, t, s] = await Promise.all([
        api("categories/"),
        api(`transactions/?month=${month}`),
        api(`summary/?month=${month}`),
      ]);
      setCategories(c.categories);
      setTransactions(t.transactions);
      setSummary(s);
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [month]);

  useEffect(() => {
    api("bootstrap/")
      .then(refresh)
      .catch((e) => {
        setError(e.message);
        setLoading(false);
      });
  }, [refresh]);

  const filtered = useMemo(
    () =>
      transactions.filter(
        (item) =>
          (filter === "all" || item.kind === filter) &&
          (!categoryFilter || String(item.category_id) === categoryFilter) &&
          `${item.category} ${item.note}`
            .toLowerCase()
            .includes(search.trim().toLowerCase()),
      ),
    [transactions, filter, categoryFilter, search],
  );
  const transactionCategories = useMemo(
    () =>
      [
        ...new Map(
          transactions.map((item) => [item.category_id, item.category]),
        ).entries(),
      ].sort((a, b) => a[1].localeCompare(b[1], "ru")),
    [transactions],
  );
  const expense = Number(summary?.expense || 0);
  const chart = useMemo(() => {
    const [year, monthNumber] = month.split("-").map(Number);
    const lastDay = new Date(year, monthNumber, 0).getDate();
    const days = Array.from({ length: 6 }, () => ({ income: 0, expense: 0 }));
    transactions
      .filter((item) => !item.reverses_id && !item.is_reversed)
      .forEach((item) => {
        const index = Math.min(
          5,
          Math.floor((Number(item.occurred_on.slice(-2)) - 1) / 5),
        );
        days[index][item.kind] += Number(item.amount);
      });
    const max = Math.max(
      ...days.flatMap((day) => [day.income, day.expense]),
      1,
    );
    return days.map((values, index) => ({
      ...values,
      incomeHeight: values.income
        ? Math.max(4, (values.income / max) * 100)
        : 0,
      expenseHeight: values.expense
        ? Math.max(4, (values.expense / max) * 100)
        : 0,
      label: `${index * 5 + 1}–${index === 5 ? lastDay : index * 5 + 5}`,
    }));
  }, [transactions, month]);

  const openTransaction = (kind = "expense") => {
    const first = categories.find((c) => c.kind === kind);
    const day = month === currentMonth() ? today().slice(-2) : "01";
    setError("");
    setForm({
      kind,
      category_id: first?.id || "",
      amount: "",
      occurred_on: `${month}-${day}`,
      note: "",
    });
    setModal("transaction");
  };
  const saveTransaction = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      await api("transactions/", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setModal(null);
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };
  const saveCategory = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      await api(
        editingCategoryId ? `categories/${editingCategoryId}/` : "categories/",
        {
          method: editingCategoryId ? "PATCH" : "POST",
          body: JSON.stringify(categoryForm),
        },
      );
      setModal(null);
      setEditingCategoryId(null);
      setCategoryForm({ name: "", kind: "expense", color: "#8B7EF5" });
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };
  const openCategory = (item = null) => {
    setError("");
    setEditingCategoryId(item?.id || null);
    setCategoryForm(
      item
        ? { name: item.name, kind: item.kind, color: item.color }
        : { name: "", kind: "expense", color: "#8B7EF5" },
    );
    setModal("category");
  };
  const deleteCategory = async (item) => {
    if (
      !window.confirm(
        `Убрать категорию «${item.name}»? Она исчезнет из списка для новых операций. Существующие операции останутся в истории.`,
      )
    )
      return;
    try {
      await api(`categories/${item.id}/`, { method: "DELETE" });
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  };
  const saveBudget = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      await api("budget/", {
        method: "PUT",
        body: JSON.stringify({ month, amount: budgetAmount }),
      });
      setModal(null);
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };
  const deleteBudget = async () => {
    if (!window.confirm(`Удалить лимит расходов за ${monthName(month)}?`))
      return;
    try {
      await api(`budget/?month=${month}`, { method: "DELETE" });
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  };
  const saveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setProfileSaved(false);
    try {
      const result = await api("profile/", {
        method: "PATCH",
        body: JSON.stringify(profileForm),
      });
      onUserChange(result.user);
      setProfileForm({ name: result.user.name, email: result.user.email });
      setProfileSaved(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };
  const reverseTransaction = async (item) => {
    const change =
      item.occurred_on <= today()
        ? Number(item.amount) * (item.kind === "expense" ? 1 : -1)
        : 0;
    const expected = Number(summary?.current_balance || 0) + change;
    if (
      !window.confirm(
        `Отменить операцию? Исходная запись останется в истории, а сумма будет компенсирована отдельной корректировкой.\n\nТекущий остаток после отмены: ${rub(expected)}.`,
      )
    )
      return;
    try {
      await api(`transactions/${item.id}/reverse/`, { method: "POST" });
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  };
  const choosePage = (next) => {
    setPage(next);
    setMobileNav(false);
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileNav ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark">
            <Wallet size={23} strokeWidth={2.2} />
          </div>
          <span>
            balance<span className="brand-dot">.</span>
          </span>
        </div>
        <div className="nav-group-label">РАБОЧЕЕ ПРОСТРАНСТВО</div>
        <nav className="nav-list" aria-label="Разделы">
          <button
            className={page === "dashboard" ? "active" : ""}
            onClick={() => choosePage("dashboard")}
          >
            <LayoutDashboard size={19} /> Обзор
          </button>
          <button
            className={page === "transactions" ? "active" : ""}
            onClick={() => choosePage("transactions")}
          >
            <ArrowLeftRight size={19} /> Операции
          </button>
          <button
            className={page === "categories" ? "active" : ""}
            onClick={() => choosePage("categories")}
          >
            <SlidersHorizontal size={19} /> Категории
          </button>
          <button
            className={page === "profile" ? "active" : ""}
            onClick={() => choosePage("profile")}
          >
            <Settings2 size={19} /> Профиль
          </button>
        </nav>
        <div className="sidebar-bottom">
          <div className="help-card">
            <CircleHelp size={21} />
            <strong>Прототип проекта</strong>
            <p>Учёт доходов и расходов в одном месте.</p>
          </div>
          <div className="profile">
            <div className="avatar">{user.name.slice(0, 1).toUpperCase()}</div>
            <div>
              <strong>{user.name}</strong>
              <small>{user.email}</small>
            </div>
            <ChevronDown size={16} />
          </div>
          <button className="logout-button" onClick={onLogout}>
            <LogOut size={17} /> Выйти из аккаунта
          </button>
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <button
            className="mobile-menu icon-button"
            aria-label="Открыть меню"
            onClick={() => setMobileNav(!mobileNav)}
          >
            <Menu size={23} />
          </button>
          <div className="breadcrumb">
            Личный бюджет <ChevronRight size={15} />{" "}
            <strong>
              {page === "dashboard"
                ? "Обзор"
                : page === "transactions"
                  ? "Операции"
                  : page === "categories"
                    ? "Категории"
                    : "Профиль"}
            </strong>
          </div>
          <div className="topbar-right">
            <span className="live-dot" /> Данные сохранены локально{" "}
            <div className="avatar avatar-small">
              {user.name.slice(0, 1).toUpperCase()}
            </div>
          </div>
        </header>
        <div className="content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">ВАШИ ФИНАНСЫ ПОД КОНТРОЛЕМ</div>
              <h1>
                {page === "dashboard"
                  ? "Обзор бюджета"
                  : page === "transactions"
                    ? "Операции"
                    : page === "categories"
                      ? "Категории"
                      : "Профиль"}
              </h1>
              <p>
                {page === "dashboard"
                  ? "Всё важное о ваших деньгах за выбранный месяц."
                  : page === "transactions"
                    ? "История доходов и расходов за выбранный месяц."
                    : page === "categories"
                      ? "Настройте категории для удобного учёта."
                      : "Ваши личные данные и адрес для входа."}
              </p>
            </div>
            <div className="heading-actions">
              {page !== "categories" && page !== "profile" && (
                <MonthControl
                  month={month}
                  setMonth={(next) => {
                    setMonth(next);
                    setCategoryFilter("");
                  }}
                />
              )}
              {page !== "profile" && (
                <button
                  className="primary-button"
                  onClick={() =>
                    page === "categories" ? openCategory() : openTransaction()
                  }
                >
                  <Plus size={18} />
                  {page === "categories"
                    ? "Новая категория"
                    : "Добавить операцию"}
                </button>
              )}
            </div>
          </div>
          {error && (
            <div className="error-banner" role="alert">
              {error}
              <button onClick={() => setError("")} aria-label="Скрыть">
                <X size={16} />
              </button>
            </div>
          )}
          {loading ? (
            <div className="loading">Загружаем данные…</div>
          ) : page === "profile" ? (
            <section className="panel profile-panel">
              <div className="panel-heading">
                <div>
                  <h2>Данные профиля</h2>
                  <p>Изменения сохраняются в вашем аккаунте.</p>
                </div>
              </div>
              <form className="profile-form" onSubmit={saveProfile}>
                <label>
                  Ваше имя
                  <input
                    required
                    maxLength="60"
                    value={profileForm.name}
                    onChange={(e) => {
                      setProfileSaved(false);
                      setProfileForm({ ...profileForm, name: e.target.value });
                    }}
                  />
                </label>
                <label>
                  Электронная почта
                  <input
                    required
                    type="email"
                    maxLength="150"
                    value={profileForm.email}
                    onChange={(e) => {
                      setProfileSaved(false);
                      setProfileForm({ ...profileForm, email: e.target.value });
                    }}
                  />
                </label>
                <div className="profile-submit">
                  <button className="primary-button" disabled={saving}>
                    <Check size={17} />
                    {saving ? "Сохраняем…" : "Сохранить изменения"}
                  </button>
                  {profileSaved && (
                    <span role="status">Изменения сохранены</span>
                  )}
                </div>
              </form>
            </section>
          ) : page === "categories" ? (
            <section className="panel categories-panel">
              <div className="panel-heading">
                <div>
                  <h2>Все категории</h2>
                  <p>{categories.length} категорий для учёта операций</p>
                </div>
              </div>
              <div className="category-grid">
                {categories.map((item) => (
                  <div className="category-card" key={item.id}>
                    <IconBadge kind={item.kind} color={item.color} />
                    <div className="category-card-text">
                      <strong>{item.name}</strong>
                      <small>
                        {item.kind === "income" ? "Доход" : "Расход"}
                      </small>
                    </div>
                    <div className="category-actions">
                      <button
                        type="button"
                        onClick={() => openCategory(item)}
                        aria-label={`Изменить категорию ${item.name}`}
                        title="Изменить"
                      >
                        <Pencil size={15} />
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteCategory(item)}
                        aria-label={`Удалить категорию ${item.name}`}
                        title="Удалить"
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          ) : (
            <>
              {page === "dashboard" && (
                <>
                  <div className="stats-grid">
                    <StatCard
                      title="Сейчас на счету"
                      value={summary?.current_balance}
                      icon={Wallet}
                      tone="balance"
                      note="Все операции по сегодняшний день"
                    />
                    <StatCard
                      title="Доходы"
                      value={summary?.income}
                      icon={ArrowDownLeft}
                      tone="income"
                      note="Поступления за месяц"
                    />
                    <StatCard
                      title="Расходы"
                      value={summary?.expense}
                      icon={ArrowUpRight}
                      tone="expense"
                      note="Траты за месяц"
                    />
                  </div>
                  <section className="panel budget-panel">
                    <div className="panel-heading">
                      <div>
                        <h2>Лимит расходов на {monthName(month)}</h2>
                        <p>Планирование трат за выбранный месяц</p>
                      </div>
                      <div className="budget-actions">
                        <button
                          className="text-button"
                          onClick={() => {
                            setBudgetAmount(summary?.budget_limit || "");
                            setError("");
                            setModal("budget");
                          }}
                        >
                          {summary?.budget_limit
                            ? "Изменить лимит"
                            : "Установить лимит"}
                        </button>
                        {summary?.budget_limit && (
                          <button
                            className="icon-button"
                            onClick={deleteBudget}
                            aria-label="Удалить лимит"
                            title="Удалить лимит"
                          >
                            <Trash2 size={16} />
                          </button>
                        )}
                      </div>
                    </div>
                    {summary?.budget_limit ? (
                      <>
                        <div className="budget-values">
                          <div>
                            <small>Потрачено</small>
                            <strong>{rub(summary.budget_spent)}</strong>
                          </div>
                          <div>
                            <small>
                              {Number(summary.budget_remaining) < 0
                                ? "Превышение"
                                : "Осталось"}
                            </small>
                            <strong
                              className={
                                Number(summary.budget_remaining) < 0
                                  ? "budget-over"
                                  : ""
                              }
                            >
                              {rub(Math.abs(Number(summary.budget_remaining)))}
                            </strong>
                          </div>
                          <div>
                            <small>Лимит</small>
                            <strong>{rub(summary.budget_limit)}</strong>
                          </div>
                        </div>
                        <div
                          className="budget-progress"
                          role="progressbar"
                          aria-label="Использование лимита"
                          aria-valuenow={Math.min(
                            Number(summary.budget_spent),
                            Number(summary.budget_limit),
                          )}
                          aria-valuemin={0}
                          aria-valuemax={Number(summary.budget_limit)}
                        >
                          <span
                            className={
                              Number(summary.budget_remaining) < 0 ? "over" : ""
                            }
                            style={{
                              width: `${Math.min(100, (Number(summary.budget_spent) / Number(summary.budget_limit)) * 100)}%`,
                            }}
                          />
                        </div>
                      </>
                    ) : (
                      <p className="budget-empty">
                        Задайте лимит, чтобы видеть, сколько ещё можно потратить
                        в этом месяце.
                      </p>
                    )}
                  </section>
                  <div className="insights-grid">
                    <section className="panel chart-panel">
                      <div className="panel-heading">
                        <div>
                          <h2>Динамика доходов и расходов</h2>
                          <p>Суммы по периодам выбранного месяца</p>
                        </div>
                        <span className="subtle-pill">{monthName(month)}</span>
                      </div>
                      <div
                        className="bar-chart"
                        aria-label="Доходы и расходы по периодам месяца"
                      >
                        {chart.map((bar) => (
                          <div
                            className="bar-column"
                            key={bar.label}
                            title={`${bar.label}: доходы ${rub(bar.income)}, расходы ${rub(bar.expense)}`}
                          >
                            <div className="bar-pair">
                              <div
                                className="bar-track"
                                aria-label={`Доходы ${rub(bar.income)}`}
                              >
                                <div
                                  className="bar-fill income-fill"
                                  style={{ height: `${bar.incomeHeight}%` }}
                                />
                              </div>
                              <div
                                className="bar-track"
                                aria-label={`Расходы ${rub(bar.expense)}`}
                              >
                                <div
                                  className="bar-fill expense-fill"
                                  style={{ height: `${bar.expenseHeight}%` }}
                                />
                              </div>
                            </div>
                            <span>{bar.label}</span>
                          </div>
                        ))}
                      </div>
                      <div className="chart-legend">
                        <span>
                          <i className="income-dot" />
                          Доходы
                        </span>
                        <span>
                          <i className="expense-dot" />
                          Расходы
                        </span>
                      </div>
                    </section>
                    <section className="panel breakdown-panel">
                      <div className="panel-heading">
                        <div>
                          <h2>По категориям</h2>
                          <p>Структура расходов</p>
                        </div>
                        <Settings2 size={18} className="muted-icon" />
                      </div>
                      {summary?.breakdown.length ? (
                        <>
                          <div
                            className="donut"
                            style={{
                              background: `conic-gradient(${summary.breakdown
                                .reduce((parts, item, i) => {
                                  const start =
                                    (summary.breakdown
                                      .slice(0, i)
                                      .reduce(
                                        (sum, x) => sum + Number(x.total),
                                        0,
                                      ) /
                                      expense) *
                                    100;
                                  parts.push(
                                    `${item.color} ${start}% ${start + (Number(item.total) / expense) * 100}%`,
                                  );
                                  return parts;
                                }, [])
                                .join(", ")})`,
                            }}
                          >
                            <div>
                              <small>Всего расходов</small>
                              <strong>{rub(expense)}</strong>
                            </div>
                          </div>
                          <div className="breakdown-list">
                            {summary.breakdown.map((item) => (
                              <div key={item.name}>
                                <span>
                                  <i style={{ background: item.color }} />
                                  {item.name}
                                </span>
                                <strong>
                                  {Math.round(
                                    (Number(item.total) / expense) * 100,
                                  )}
                                  %
                                </strong>
                              </div>
                            ))}
                          </div>
                        </>
                      ) : (
                        <div className="empty-small">
                          Расходы появятся здесь после добавления операции.
                        </div>
                      )}
                    </section>
                  </div>
                </>
              )}
              <section className="panel transactions-panel">
                <div className="panel-heading table-heading">
                  <div>
                    <h2>
                      {page === "dashboard"
                        ? "Последние операции"
                        : "Все операции"}
                    </h2>
                    <p>
                      {filtered.length} операций за {monthName(month)}
                    </p>
                  </div>
                  {page === "dashboard" && (
                    <button
                      className="text-button"
                      onClick={() => choosePage("transactions")}
                    >
                      Показать все <ChevronRight size={16} />
                    </button>
                  )}
                </div>
                <div className="table-tools">
                  <div className="search-box">
                    <Search size={17} />
                    <input
                      aria-label="Поиск операций"
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      placeholder="Поиск по операциям"
                    />
                  </div>
                  <select
                    className="category-filter"
                    aria-label="Фильтр по категории"
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value)}
                  >
                    <option value="">Все категории</option>
                    {transactionCategories.map(([id, name]) => (
                      <option value={id} key={id}>
                        {name}
                      </option>
                    ))}
                  </select>
                  <div className="filter-tabs">
                    <button
                      className={filter === "all" ? "selected" : ""}
                      onClick={() => setFilter("all")}
                    >
                      Все
                    </button>
                    <button
                      className={filter === "expense" ? "selected" : ""}
                      onClick={() => setFilter("expense")}
                    >
                      Расходы
                    </button>
                    <button
                      className={filter === "income" ? "selected" : ""}
                      onClick={() => setFilter("income")}
                    >
                      Доходы
                    </button>
                  </div>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>ОПЕРАЦИЯ</th>
                        <th>КАТЕГОРИЯ</th>
                        <th>ДАТА</th>
                        <th className="amount-cell">СУММА</th>
                        <th></th>
                      </tr>
                    </thead>
                    <tbody>
                      {filtered
                        .slice(0, page === "dashboard" ? 5 : 500)
                        .map((item) => (
                          <tr key={item.id}>
                            <td>
                              <div className="transaction-title">
                                <IconBadge
                                  kind={item.kind}
                                  color={item.color}
                                />
                                <strong>{item.note || item.category}</strong>
                              </div>
                            </td>
                            <td>
                              <span className="category-tag">
                                {item.category}
                              </span>
                            </td>
                            <td>{fmtDate(item.occurred_on)}</td>
                            <td
                              className={`amount-cell ${item.kind === "income" ? "positive" : ""}`}
                            >
                              {item.kind === "income" ? "+" : "−"}
                              {rub(item.amount)}
                            </td>
                            <td>
                              {item.reverses_id ? (
                                <span className="transaction-status">
                                  Корректировка
                                </span>
                              ) : item.is_reversed ? (
                                <span className="transaction-status">
                                  Отменена
                                </span>
                              ) : (
                                <button
                                  className="reverse-button"
                                  onClick={() => reverseTransaction(item)}
                                  aria-label="Отменить операцию"
                                  title="Отменить операцию"
                                >
                                  <RotateCcw size={15} /> Отменить
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                  {!filtered.length && (
                    <div className="empty-table">
                      Операций пока нет. Добавьте первую операцию или измените
                      фильтр.
                    </div>
                  )}
                </div>
              </section>
            </>
          )}
        </div>
      </main>
      {modal === "transaction" && (
        <Modal title="Новая операция" onClose={() => setModal(null)}>
          <form onSubmit={saveTransaction}>
            {error && (
              <div className="form-error" role="alert">
                {error}
              </div>
            )}
            <div className="kind-toggle">
              <button
                type="button"
                className={form.kind === "expense" ? "active expense-tab" : ""}
                onClick={() =>
                  setForm({
                    ...form,
                    kind: "expense",
                    category_id:
                      categories.find((c) => c.kind === "expense")?.id || "",
                  })
                }
              >
                Расход
              </button>
              <button
                type="button"
                className={form.kind === "income" ? "active income-tab" : ""}
                onClick={() =>
                  setForm({
                    ...form,
                    kind: "income",
                    category_id:
                      categories.find((c) => c.kind === "income")?.id || "",
                  })
                }
              >
                Доход
              </button>
            </div>
            <label>
              Сумма, ₽
              <input
                type="number"
                min="0.01"
                step="0.01"
                required
                autoFocus
                value={form.amount}
                onChange={(e) => setForm({ ...form, amount: e.target.value })}
                placeholder="0,00"
              />
            </label>
            <label>
              Категория
              <select
                required
                value={form.category_id}
                onChange={(e) =>
                  setForm({ ...form, category_id: e.target.value })
                }
              >
                <option value="">Выберите категорию</option>
                {categories
                  .filter((c) => c.kind === form.kind)
                  .map((c) => (
                    <option value={c.id} key={c.id}>
                      {c.name}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Дата
              <input
                type="date"
                required
                value={form.occurred_on}
                onChange={(e) =>
                  setForm({ ...form, occurred_on: e.target.value })
                }
              />
            </label>
            <label>
              Описание
              <input
                maxLength="160"
                value={form.note}
                onChange={(e) => setForm({ ...form, note: e.target.value })}
                placeholder="Например, покупка продуктов"
              />
            </label>
            <div className="modal-actions">
              <button
                type="button"
                className="secondary-button"
                onClick={() => setModal(null)}
              >
                Отмена
              </button>
              <button className="primary-button" disabled={saving}>
                <Check size={17} />
                {saving ? "Сохраняем…" : "Сохранить"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {modal === "category" && (
        <Modal
          title={editingCategoryId ? "Изменить категорию" : "Новая категория"}
          onClose={() => setModal(null)}
        >
          <form onSubmit={saveCategory}>
            {error && (
              <div className="form-error" role="alert">
                {error}
              </div>
            )}
            <label>
              Название
              <input
                required
                maxLength="60"
                autoFocus
                value={categoryForm.name}
                onChange={(e) =>
                  setCategoryForm({ ...categoryForm, name: e.target.value })
                }
                placeholder="Например, здоровье"
              />
            </label>
            <label>
              Тип
              <select
                value={categoryForm.kind}
                onChange={(e) =>
                  setCategoryForm({ ...categoryForm, kind: e.target.value })
                }
              >
                <option value="expense">Расход</option>
                <option value="income">Доход</option>
              </select>
            </label>
            <label>
              Цвет
              <input
                type="color"
                value={categoryForm.color}
                onChange={(e) =>
                  setCategoryForm({ ...categoryForm, color: e.target.value })
                }
              />
            </label>
            <div className="modal-actions">
              <button
                type="button"
                className="secondary-button"
                onClick={() => setModal(null)}
              >
                Отмена
              </button>
              <button className="primary-button" disabled={saving}>
                <Check size={17} />
                {saving
                  ? "Сохраняем…"
                  : editingCategoryId
                    ? "Сохранить"
                    : "Создать"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {modal === "budget" && (
        <Modal
          title={`Лимит на ${monthName(month)}`}
          onClose={() => setModal(null)}
        >
          <form onSubmit={saveBudget}>
            {error && (
              <div className="form-error" role="alert">
                {error}
              </div>
            )}
            <label>
              Сумма лимита, ₽
              <input
                type="number"
                min="0.01"
                max="9999999999.99"
                step="0.01"
                required
                autoFocus
                value={budgetAmount}
                onChange={(e) => setBudgetAmount(e.target.value)}
                placeholder="Например, 30000"
              />
            </label>
            <div className="modal-actions">
              <button
                type="button"
                className="secondary-button"
                onClick={() => setModal(null)}
              >
                Отмена
              </button>
              <button className="primary-button" disabled={saving}>
                <Check size={17} />
                {saving ? "Сохраняем…" : "Сохранить"}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
