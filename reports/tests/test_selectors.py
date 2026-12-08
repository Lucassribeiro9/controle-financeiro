"""Tests dos seletores do app reports."""

from datetime import date
from decimal import Decimal

from django.test import TestCase

from accounts.models import FinancialAccount
from cards.models import Card, CardStatement
from categories.models import Category
from goals.models import Goal, MonthlyGoal
from institutions.models import Institution
from reports import selectors as reports_selectors
from reports.selectors import (
    get_account_net_worth,
    get_card_statements,
    get_category_expense_share,
    get_category_expense_breakdown,
    get_dashboard_chart_payload,
    get_goal_summary,
    get_monthly_cashflow_series,
    get_monthly_dashboard,
    get_monthly_expense_total,
    get_monthly_income_total,
    get_uncategorized_expense_alert,
)
from transactions.models import Transaction, Transfer


class ReportSelectorTests(TestCase):
    """Garante as consultas principais para dashboards e relatorios."""

    def setUp(self):
        """Cria dados base para cenarios de relatorio."""

        self.institution = Institution.objects.create(name="Inter", code="077")
        self.account = FinancialAccount.objects.create(
            name="Conta corrente",
            institution=self.institution,
            account_type=FinancialAccount.AccountType.CHECKING,
            balance=Decimal("1000.00"),
        )
        self.savings_account = FinancialAccount.objects.create(
            name="Poupanca",
            institution=self.institution,
            account_type=FinancialAccount.AccountType.SAVINGS,
            balance=Decimal("500.00"),
        )
        self.usd_account = FinancialAccount.objects.create(
            name="Conta global",
            institution=self.institution,
            account_type=FinancialAccount.AccountType.GLOBAL,
            currency=FinancialAccount.Currency.USD,
            balance=Decimal("100.00"),
        )
        self.inactive_account = FinancialAccount.objects.create(
            name="Conta encerrada",
            institution=self.institution,
            account_type=FinancialAccount.AccountType.CHECKING,
            balance=Decimal("999.00"),
            is_active=False,
        )
        self.food_category = Category.objects.create(name="Alimentacao")
        self.transport_category = Category.objects.create(name="Transporte")
        self.benefit_card = Card.objects.create(
            name="Caju VA",
            institution=self.institution,
            card_type=Card.CardType.BENEFIT,
            estimated_balance=Decimal("300.00"),
            balance=Decimal("300.00"),
        )

    def test_monthly_income_total_sums_income_for_period(self):
        """Deve somar receitas do mes informado."""

        Transaction.objects.create(
            description="Salario",
            amount=Decimal("5000.00"),
            transaction_type=Transaction.TransactionType.INCOME,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            date=date(2026, 5, 5),
        )
        Transaction.objects.create(
            description="Receita de outro mes",
            amount=Decimal("100.00"),
            transaction_type=Transaction.TransactionType.INCOME,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            date=date(2026, 6, 5),
        )

        total = get_monthly_income_total(year=2026, month=5)

        self.assertEqual(total, Decimal("5000.00"))

    def test_monthly_expense_total_sums_expenses_for_period(self):
        """Deve somar despesas do mes informado."""

        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("250.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.food_category,
            date=date(2026, 5, 10),
        )
        Transaction.objects.create(
            description="Onibus",
            amount=Decimal("50.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PENDING,
            account=self.account,
            category=self.transport_category,
            date=date(2026, 5, 11),
        )

        total = get_monthly_expense_total(year=2026, month=5)

        self.assertEqual(total, Decimal("300.00"))

    def test_monthly_totals_ignore_forecasted_ignored_and_canceled(self):
        """Nao deve somar transacoes previstas, ignoradas ou canceladas."""

        for status in (
            Transaction.PaymentStatus.FORECASTED,
            Transaction.PaymentStatus.IGNORED,
            Transaction.PaymentStatus.CANCELED,
        ):
            Transaction.objects.create(
                description=f"Despesa {status}",
                amount=Decimal("100.00"),
                transaction_type=Transaction.TransactionType.EXPENSE,
                status=status,
                account=self.account,
                category=self.food_category,
                date=date(2026, 5, 10),
            )

        total = get_monthly_expense_total(year=2026, month=5)

        self.assertEqual(total, Decimal("0.00"))

    def test_monthly_expense_total_includes_benefit_purchase(self):
        """Compra de beneficio deve ser classificada como despesa nos relatorios."""

        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("250.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.food_category,
            date=date(2026, 5, 10),
        )
        Transaction.objects.create(
            description="Almoco",
            amount=Decimal("35.00"),
            transaction_type=Transaction.TransactionType.BENEFIT_PURCHASE,
            status=Transaction.PaymentStatus.PENDING,
            card=self.benefit_card,
            category=self.food_category,
            date=date(2026, 5, 11),
        )

        total = get_monthly_expense_total(year=2026, month=5)

        self.assertEqual(total, Decimal("285.00"))

    def test_category_expense_breakdown_groups_expenses_by_category(self):
        """Deve agrupar despesas por categoria e ordenar por maior valor."""

        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("200.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.food_category,
            date=date(2026, 5, 10),
        )
        Transaction.objects.create(
            description="Restaurante",
            amount=Decimal("100.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.food_category,
            date=date(2026, 5, 11),
        )
        Transaction.objects.create(
            description="Onibus",
            amount=Decimal("50.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.transport_category,
            date=date(2026, 5, 12),
        )

        breakdown = get_category_expense_breakdown(year=2026, month=5)

        self.assertEqual(breakdown[0]["category_id"], self.food_category.id)
        self.assertEqual(breakdown[0]["category__name"], "Alimentacao")
        self.assertEqual(breakdown[0]["total_amount"], Decimal("300.00"))
        self.assertEqual(breakdown[1]["category_id"], self.transport_category.id)
        self.assertEqual(breakdown[1]["total_amount"], Decimal("50.00"))

    def test_category_expense_breakdown_includes_benefit_purchase(self):
        """Detalhamento por categoria deve incluir compra de beneficio."""

        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("200.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.food_category,
            date=date(2026, 5, 10),
        )
        Transaction.objects.create(
            description="Almoco",
            amount=Decimal("35.00"),
            transaction_type=Transaction.TransactionType.BENEFIT_PURCHASE,
            status=Transaction.PaymentStatus.PENDING,
            card=self.benefit_card,
            category=self.food_category,
            date=date(2026, 5, 11),
        )

        breakdown = get_category_expense_breakdown(year=2026, month=5)

        self.assertEqual(breakdown[0]["category_id"], self.food_category.id)
        self.assertEqual(breakdown[0]["total_amount"], Decimal("235.00"))

    def test_category_expense_share_calculates_visual_percentages(self):
        """Deve calcular percentuais por categoria para o painel visual."""

        Transaction.objects.create(
            description="Mercado",
            amount=Decimal("300.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.food_category,
            date=date(2026, 5, 10),
        )
        Transaction.objects.create(
            description="Onibus",
            amount=Decimal("100.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.transport_category,
            date=date(2026, 5, 12),
        )

        share = get_category_expense_share(year=2026, month=5)

        self.assertEqual(share[0]["category_name"], "Alimentacao")
        self.assertEqual(share[0]["total_amount"], Decimal("300.00"))
        self.assertEqual(share[0]["percentage"], 75)
        self.assertEqual(share[1]["category_name"], "Transporte")
        self.assertEqual(share[1]["percentage"], 25)
        self.assertNotIn("color", share[0])

    def test_monthly_cashflow_series_returns_visual_periods(self):
        """Deve montar serie mensal com saldo e altura das barras."""

        Transaction.objects.create(
            description="Receita antiga",
            amount=Decimal("1200.00"),
            transaction_type=Transaction.TransactionType.INCOME,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            date=date(2025, 12, 5),
        )
        Transaction.objects.create(
            description="Despesa abril",
            amount=Decimal("1000.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.food_category,
            date=date(2026, 4, 10),
        )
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
            category=self.food_category,
            date=date(2026, 5, 10),
        )
        Transaction.objects.create(
            description="Almoco",
            amount=Decimal("35.00"),
            transaction_type=Transaction.TransactionType.BENEFIT_PURCHASE,
            status=Transaction.PaymentStatus.PENDING,
            card=self.benefit_card,
            category=self.food_category,
            date=date(2026, 5, 11),
        )

        series = get_monthly_cashflow_series(year=2026, month=5, range_months=6)

        self.assertEqual(len(series), 6)
        self.assertEqual(series[0]["label"], "dez/2025")
        self.assertEqual(series[-1]["label"], "mai/2026")
        self.assertEqual(series[-1]["balance"], Decimal("4665.00"))
        self.assertEqual(series[-1]["value_label"], "4,7 mil")
        self.assertEqual(series[-1]["bar_height"], 100)
        self.assertTrue(series[-2]["is_negative"])

    def test_dashboard_chart_payload_returns_serializable_values(self):
        """Deve montar dados numericos para o Chart.js."""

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
            category=self.food_category,
            date=date(2026, 5, 10),
        )

        payload = get_dashboard_chart_payload(year=2026, month=5, range_months=6)

        self.assertEqual(payload["labels"][-1], "mai/2026")
        self.assertEqual(payload["income"][-1], 5000.0)
        self.assertEqual(payload["expenses"][-1], 300.0)
        self.assertEqual(payload["balance"][-1], 4700.0)
        self.assertEqual(payload["categories"]["labels"], ["Alimentacao"])
        self.assertEqual(payload["categories"]["values"], [300.0])
        self.assertEqual(payload["currency"], "BRL")

    def test_uncategorized_expense_alert_highlights_large_uncategorized_share(self):
        """Deve destacar concentracao alta de gastos sem categoria."""

        Transaction.objects.create(
            description="Compra sem categoria",
            amount=Decimal("980.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            date=date(2026, 5, 10),
        )
        Transaction.objects.create(
            description="Onibus",
            amount=Decimal("20.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=self.transport_category,
            date=date(2026, 5, 12),
        )

        alert = get_uncategorized_expense_alert(year=2026, month=5)

        self.assertEqual(alert["percentage"], 98)
        self.assertEqual(alert["amount"], Decimal("980.00"))

    def test_account_net_worth_groups_active_accounts_by_currency(self):
        """Deve somar patrimonio por moeda considerando apenas contas ativas."""

        net_worth = list(get_account_net_worth())

        self.assertEqual(
            net_worth,
            [
                {"currency": FinancialAccount.Currency.BRL, "total": Decimal("1500.00")},
                {"currency": FinancialAccount.Currency.USD, "total": Decimal("100.00")},
            ],
        )

    def test_card_statements_returns_statements_for_period(self):
        """Deve listar faturas do mes informado."""

        card = Card.objects.create(
            name="Inter Gold",
            institution=self.institution,
            card_type=Card.CardType.CREDIT,
            credit_limit=Decimal("5000.00"),
            statement_closing_day=20,
            statement_due_day=27,
            payment_account=self.account,
        )
        statement = CardStatement.objects.create(
            card=card,
            year=2026,
            month=5,
            closed_amount=Decimal("1200.00"),
            paid_amount=Decimal("400.00"),
            closing_date=date(2026, 5, 20),
            due_date=date(2026, 5, 27),
            status=CardStatement.StatementStatus.PARTIALLY_PAID,
            payment_account=self.account,
        )
        CardStatement.objects.create(
            card=card,
            year=2026,
            month=6,
            closing_date=date(2026, 6, 20),
            due_date=date(2026, 6, 27),
            payment_account=self.account,
        )

        statements = list(get_card_statements(year=2026, month=5))

        self.assertEqual(statements, [statement])
        self.assertEqual(statements[0].card, card)

    def test_goal_summary_returns_monthly_goals_for_period(self):
        """Deve listar metas mensais do periodo informado."""

        goal = Goal.objects.create(
            name="Reserva de emergencia",
            goal_type=Goal.GoalType.ACCUMULATION,
            target_amount=Decimal("10000.00"),
            start_date=date(2026, 5, 1),
        )
        monthly_goal = MonthlyGoal.objects.create(
            goal=goal,
            year=2026,
            month=5,
            target_amount=Decimal("400.00"),
            current_amount=Decimal("250.00"),
            status=MonthlyGoal.Status.ON_TRACK,
        )
        MonthlyGoal.objects.create(
            goal=goal,
            year=2026,
            month=6,
            target_amount=Decimal("400.00"),
        )

        goals = list(get_goal_summary(year=2026, month=5))

        self.assertEqual(goals, [monthly_goal])
        self.assertEqual(goals[0].goal, goal)

    def test_goal_summary_calculates_status_without_visiting_goals_page(self):
        """Painel mostra status calculado e nao grava (ADR-016)."""

        category = Category.objects.create(name="Delivery")
        goal = Goal.objects.create(
            name="Reduzir delivery",
            goal_type=Goal.GoalType.REDUCTION,
            category=category,
            target_amount=Decimal("1.00"),
            start_date=date(2026, 5, 1),
        )
        monthly_goal = MonthlyGoal.objects.create(
            goal=goal,
            year=2026,
            month=5,
            target_amount=Decimal("1.00"),
            status=MonthlyGoal.Status.ON_TRACK,
        )
        Transaction.objects.create(
            description="Pizza",
            amount=Decimal("400.00"),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            category=category,
            date=date(2026, 5, 10),
        )
        before = MonthlyGoal.objects.values().get(pk=monthly_goal.pk)

        goals = list(get_goal_summary(year=2026, month=5))

        self.assertEqual(goals[0].status, MonthlyGoal.Status.MISSED)
        self.assertEqual(goals[0].current_amount, Decimal("400.00"))
        self.assertEqual(MonthlyGoal.objects.values().get(pk=monthly_goal.pk), before)

    def test_monthly_dashboard_returns_expected_payload(self):
        """Deve montar payload consolidado do painel mensal."""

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
            category=self.food_category,
            date=date(2026, 5, 10),
        )
        Transfer.objects.create(
            description="Aporte",
            amount=Decimal("100.00"),
            from_account=self.account,
            destination_account=self.savings_account,
            date=date(2026, 5, 15),
        )

        dashboard = get_monthly_dashboard(year=2026, month=5)

        self.assertEqual(dashboard["year"], 2026)
        self.assertEqual(dashboard["month"], 5)
        self.assertEqual(dashboard["income_total"], Decimal("5000.00"))
        self.assertEqual(dashboard["expense_total"], Decimal("300.00"))
        self.assertEqual(dashboard["monthly_balance"], Decimal("4700.00"))
        self.assertEqual(dashboard["range_months"], 12)
        self.assertEqual(dashboard["cashflow_series"][-1]["balance"], Decimal("4700.00"))
        self.assertEqual(dashboard["chartjs_payload"]["balance"][-1], 4700.0)
        self.assertIsNone(dashboard["uncategorized_expense_alert"])
        self.assertEqual(dashboard["category_expenses"][0]["total_amount"], Decimal("300.00"))
        self.assertEqual(dashboard["category_expense_share"][0]["percentage"], 100)
        self.assertNotIn("colors", dashboard["chartjs_payload"]["categories"])

    def _create_expense(self, *, amount, category=None, day=10):
        return Transaction.objects.create(
            description="Gasto",
            amount=Decimal(amount),
            transaction_type=Transaction.TransactionType.EXPENSE,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            category=category,
            date=date(2026, 5, day),
        )

    def test_monthly_dashboard_computes_series_and_breakdown_once(self):
        """Deve calcular serie e detalhamento uma vez so no painel."""

        Transaction.objects.create(
            description="Salario",
            amount=Decimal("5000.00"),
            transaction_type=Transaction.TransactionType.INCOME,
            status=Transaction.PaymentStatus.PAID,
            account=self.account,
            date=date(2026, 5, 5),
        )
        self._create_expense(amount="300.00", category=self.food_category)
        self._create_expense(amount="80.00", category=None, day=11)

        # receita, despesa, serie, detalhamento, metas mensais e categorias
        # em risco. Patrimonio e extratos sao querysets lazy.
        with self.assertNumQueries(6):
            get_monthly_dashboard(year=2026, month=5)

    def test_chart_colors_palette_was_removed(self):
        """Cor de categoria vem do CSS do tema, nao de hex no selector (D3)."""

        self.assertFalse(hasattr(reports_selectors, "CHART_COLORS"))

    def test_monthly_dashboard_keeps_context_keys(self):
        """Deve manter as chaves consumidas pelo template."""

        dashboard = get_monthly_dashboard(year=2026, month=5)

        self.assertEqual(
            set(dashboard),
            {
                "year",
                "month",
                "range_months",
                "income_total",
                "expense_total",
                "monthly_balance",
                "cashflow_series",
                "chartjs_payload",
                "uncategorized_expense_alert",
                "category_expenses",
                "category_expense_share",
                "net_worth",
                "card_statements",
                "goal_summary",
                "categories_at_risk",
            },
        )

    def test_uncategorized_alert_ignores_real_category_named_sem_categoria(self):
        """Categoria real com o nome "Sem categoria" nao dispara o alerta."""

        real_category = Category.objects.create(name="Sem categoria")
        self._create_expense(amount="600.00", category=real_category)
        self._create_expense(amount="400.00", category=self.food_category, day=11)

        self.assertIsNone(get_uncategorized_expense_alert(year=2026, month=5))
        self.assertIsNone(
            get_monthly_dashboard(year=2026, month=5)["uncategorized_expense_alert"]
        )

    def test_uncategorized_share_label_uses_shared_constant(self):
        """Gasto sem categoria usa o rotulo reservado de categories.constants."""
        from categories.constants import UNCATEGORIZED_LABEL

        self._create_expense(amount="100.00", category=None)

        share = get_category_expense_share(year=2026, month=5)

        self.assertEqual(share[0]["category_name"], UNCATEGORIZED_LABEL)
