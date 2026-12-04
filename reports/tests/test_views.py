"""Tests das views do app reports."""

from datetime import date
from decimal import Decimal

from core.testing import AuthenticatedTestCase
from django.utils import timezone
from django.urls import reverse

from accounts.models import FinancialAccount
from categories.models import Category
from goals.models import Goal, MonthlyGoal
from institutions.models import Institution
from transactions.models import Transaction


class MonthlyDashboardViewTests(AuthenticatedTestCase):
    """Garante o carregamento do dashboard mensal."""

    def setUp(self):
        """Cria dados base para o dashboard."""

        self.institution = Institution.objects.create(name="Inter", code="077")
        self.account = FinancialAccount.objects.create(
            name="Conta corrente",
            institution=self.institution,
            account_type=FinancialAccount.AccountType.CHECKING,
            balance=Decimal("1000.00"),
        )
        self.category = Category.objects.create(name="Alimentacao")

    def test_monthly_dashboard_view_returns_success(self):
        """Deve renderizar o dashboard mensal."""

        response = self.client.get(
            reverse(
                "reports:monthly-dashboard",
                kwargs={"year": 2026, "month": 5},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "reports/monthly_dashboard.html")
        self.assertContains(response, "<h1>Relatório</h1>", html=True)
        self.assertContains(response, "css/pages/reports.css")
        self.assertContains(response, "dashboard-chart-data")
        self.assertContains(response, "vendor/chartjs/chart.umd.min.js")
        self.assertContains(response, "js/dashboard.js")

    def test_monthly_dashboard_page_uses_query_period(self):
        """Deve renderizar o dashboard usando mes e ano da query string."""

        response = self.client.get(
            reverse("reports:monthly-dashboard-page"),
            data={"year": 2026, "month": 5},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["year"], 2026)
        self.assertEqual(response.context["month"], 5)
        self.assertTemplateUsed(response, "reports/monthly_dashboard.html")

    def test_monthly_dashboard_page_uses_query_range(self):
        """Deve renderizar o dashboard usando intervalo visual informado."""

        response = self.client.get(
            reverse("reports:monthly-dashboard-page"),
            data={"year": 2026, "month": 5, "range": 6},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["range_months"], 6)
        self.assertContains(response, "6 meses")

    def test_monthly_dashboard_page_uses_current_period_by_default(self):
        """Deve usar o mes atual quando a query string nao informar periodo."""

        today = timezone.localdate()

        response = self.client.get(reverse("reports:monthly-dashboard-page"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["year"], today.year)
        self.assertEqual(response.context["month"], today.month)

    def test_monthly_dashboard_view_uses_selector_context(self):
        """Deve exibir totais calculados pelos selectors."""

        Transaction.objects.create(
            description="Salario",
            amount=Decimal("5000.00"),
            transaction_type=Transaction.TransactionType.INCOME,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            date=date(2026, 5, 5),
        )
        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("300.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.category,
            date=date(2026, 5, 10),
        )

        response = self.client.get(
            reverse(
                "reports:monthly-dashboard",
                kwargs={"year": 2026, "month": 5},
            )
        )

        self.assertEqual(response.context["income_total"], Decimal("5000.00"))
        self.assertEqual(response.context["expense_total"], Decimal("300.00"))
        self.assertEqual(response.context["monthly_balance"], Decimal("4700.00"))
        self.assertContains(response, "R$ 5.000,00")
        self.assertContains(response, "R$ 300,00")
        self.assertContains(response, "R$ 4.700,00")
        self.assertContains(response, "Alimentacao")

    def test_monthly_dashboard_displays_categories_at_risk(self):
        """Dashboard deve listar categorias em risco no periodo selecionado."""
        goal = Goal.objects.create(
            name="Limite Alimentacao",
            goal_type=Goal.GoalType.REDUCTION,
            target_amount=Decimal("500.00"),
            start_date=date(2026, 5, 1),
            category=self.category,
        )
        MonthlyGoal.objects.create(
            goal=goal,
            year=2026,
            month=5,
            target_amount=Decimal("500.00"),
        )
        
        # 410.00 (82% -> em risco)
        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("410.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.category,
            date=date(2026, 5, 10),
        )

        response = self.client.get(
            reverse(
                "reports:monthly-dashboard",
                kwargs={"year": 2026, "month": 5},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Limites sob atenção")
        self.assertContains(response, "Alimentacao")
        self.assertContains(response, "Em risco")
        self.assertContains(response, "R$ 410,00 de R$ 500,00")

    def test_monthly_dashboard_shows_spending_equal_to_limit_as_at_risk(self):
        """Gasto exatamente igual ao limite aparece como Em risco, nao Excedido."""
        goal = Goal.objects.create(
            name="Limite Alimentacao",
            goal_type=Goal.GoalType.REDUCTION,
            target_amount=Decimal("500.00"),
            start_date=date(2026, 5, 1),
            category=self.category,
        )
        MonthlyGoal.objects.create(
            goal=goal, year=2026, month=5, target_amount=Decimal("500.00")
        )
        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("500.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.category,
            date=date(2026, 5, 10),
        )

        response = self.client.get(
            reverse("reports:monthly-dashboard", kwargs={"year": 2026, "month": 5})
        )

        self.assertContains(response, "Em risco")
        self.assertNotContains(response, "Excedido")

    def test_monthly_dashboard_displays_categories_exceeded(self):
        """Dashboard deve listar categorias excedidas no periodo selecionado."""
        goal = Goal.objects.create(
            name="Limite Alimentacao",
            goal_type=Goal.GoalType.REDUCTION,
            target_amount=Decimal("500.00"),
            start_date=date(2026, 5, 1),
            category=self.category,
        )
        MonthlyGoal.objects.create(
            goal=goal,
            year=2026,
            month=5,
            target_amount=Decimal("500.00"),
        )
        
        # 510.00 (102% -> excedido)
        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("510.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.category,
            date=date(2026, 5, 10),
        )

        response = self.client.get(
            reverse(
                "reports:monthly-dashboard",
                kwargs={"year": 2026, "month": 5},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Limites sob atenção")
        self.assertContains(response, "Alimentacao")
        self.assertContains(response, "Excedido")
        self.assertContains(response, "R$ 510,00 de R$ 500,00")

    def test_monthly_dashboard_displays_empty_risk_state(self):
        """Dashboard deve exibir mensagem de estado vazio quando nao ha limites sob atencao."""
        response = self.client.get(
            reverse(
                "reports:monthly-dashboard",
                kwargs={"year": 2026, "month": 5},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nenhum limite sob atenção no período.")



class MonthlyDashboardVisualMarkupTests(AuthenticatedTestCase):
    """Garante a marcacao do visual novo (spec 017, R-19)."""

    url_name = "reports:monthly-dashboard"

    def setUp(self):
        self.institution = Institution.objects.create(name="Inter", code="077")
        self.account = FinancialAccount.objects.create(
            name="Conta corrente",
            institution=self.institution,
            account_type=FinancialAccount.AccountType.CHECKING,
            balance=Decimal("1000.00"),
        )
        self.category = Category.objects.create(name="Alimentacao")

    def get(self, year=2026, month=5, **query):
        return self.client.get(
            reverse(self.url_name, kwargs={"year": year, "month": month}),
            data=query,
        )

    def test_page_uses_new_components_and_no_legacy_classes(self):
        response = self.get()

        for expected in ("balance-card", "segmented", "report-grid", "<details"):
            self.assertContains(response, expected)
        for legacy in (
            "metric-card",
            "chart-panel",
            "dashboard-grid",
            "summary-grid",
            "data-table",
            "donut-meter",
            "insight-alert",
            "segment-control",
            "panel-title-row",
        ):
            self.assertNotContains(response, legacy)

    def test_empty_month_renders_empty_states(self):
        response = self.get(year=2020, month=1)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nenhuma despesa no período.")
        self.assertContains(response, "Nenhuma fatura no período.")
        self.assertContains(response, "Nenhuma meta mensal no período.")
        self.assertContains(response, "dashboard-chart-data")

    def test_period_selector_is_the_shared_partial_with_range(self):
        response = self.get(range=6)

        self.assertTemplateUsed(response, "partials/period_selector.html")
        self.assertContains(response, 'class="period-selector"', count=2)
        self.assertContains(response, "Mai/2026")
        self.assertContains(response, '<input name="range" type="hidden" value="6">', count=2)
        self.assertContains(response, 'name="month"', count=2)
        self.assertContains(response, 'class="btn btn--primary"')
        self.assertContains(response, "Filtrar")

    def test_subtitle_shows_the_month_in_full(self):
        response = self.get()

        self.assertContains(
            response, '<p class="report-header__subtitle">Maio/2026</p>', html=True
        )

    def test_period_label_and_range_title(self):
        response = self.get(range=6)

        self.assertContains(response, "Evolução (6 meses)")
        self.assertContains(
            response, 'class="segmented__item" aria-current="true"', count=1
        )

    def test_category_share_uses_progress_without_inline_color(self):
        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("300.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.category,
            date=date(2026, 5, 10),
        )

        response = self.get()

        self.assertContains(response, "progress__bar")
        self.assertContains(response, "width: 100%")
        self.assertNotContains(response, "--share-color")

    def test_uncategorized_alert_uses_alert_warning(self):
        Transaction.objects.create(
            description="Sem categoria",
            amount=Decimal("300.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            date=date(2026, 5, 10),
        )

        response = self.get()

        self.assertContains(response, "alert alert--warning")
        self.assertContains(response, "dos gastos estão sem categoria.")

    def test_summary_lists_use_summary_rows_and_status_component(self):
        goal = Goal.objects.create(
            name="Limite Alimentacao",
            goal_type=Goal.GoalType.REDUCTION,
            target_amount=Decimal("500.00"),
            start_date=date(2026, 5, 1),
            category=self.category,
        )
        MonthlyGoal.objects.create(
            goal=goal, year=2026, month=5, target_amount=Decimal("500.00")
        )
        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("410.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.category,
            date=date(2026, 5, 10),
        )

        response = self.get()

        self.assertContains(response, "summary-rows")
        self.assertContains(response, "status status--warning")
        self.assertNotContains(response, "badge badge-")
        self.assertNotContains(response, "<table")
