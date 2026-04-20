from __future__ import annotations

import csv
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "data" / "neo4j_import"


def write_csv(path: Path, header: list[str], rows: list[list[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def build_companies() -> list[list[object]]:
    return [
        ["COMP001", "安泰保险", "ATBX", "LIC-AT-001", "95501", 2003, "保险集团", "InsuranceCompany"],
        ["COMP002", "华宁保险", "HNBX", "LIC-HN-002", "95502", 2008, "综合保险", "InsuranceCompany"],
        ["COMP003", "远航保险", "YHBX", "LIC-YH-003", "95503", 2012, "寿险与健康险", "InsuranceCompany"],
    ]


def build_categories() -> list[list[object]]:
    return [
        ["CAT001", "医疗险", "覆盖住院、门诊和重大疾病医疗费用", "InsuranceCategory"],
        ["CAT002", "重疾险", "确诊约定重大疾病后给付保险金", "InsuranceCategory"],
        ["CAT003", "寿险", "以身故或全残为给付条件", "InsuranceCategory"],
        ["CAT004", "意外险", "覆盖意外伤害和意外医疗", "InsuranceCategory"],
        ["CAT005", "车险", "覆盖交强险、商业车险等场景", "InsuranceCategory"],
        ["CAT006", "年金险", "用于养老和长期资金规划", "InsuranceCategory"],
    ]


def build_products() -> list[list[object]]:
    return [
        ["PROD001", "安心百万医疗2025", "百万医疗", "1年", 980.0, "住院报销最高300万", "InsuranceProduct"],
        ["PROD002", "守护重疾尊享版", "重疾险", "20年", 5200.0, "覆盖120种重疾", "InsuranceProduct"],
        ["PROD003", "定期寿险家庭版", "寿险", "30年", 2600.0, "高性价比家庭保障", "InsuranceProduct"],
        ["PROD004", "综合意外无忧版", "意外险", "1年", 299.0, "含意外医疗和住院津贴", "InsuranceProduct"],
        ["PROD005", "家用汽车商业险2025", "车险", "1年", 4200.0, "含车损三者和驾乘险", "InsuranceProduct"],
        ["PROD006", "金享年金2025", "年金险", "15年", 12000.0, "用于养老储备", "InsuranceProduct"],
    ]


def build_customers() -> list[list[object]]:
    customers: list[list[object]] = []
    cities = ["上海", "北京", "深圳", "杭州", "成都", "南京"]
    for index in range(1, 13):
        customers.append(
            [
                f"CUST{index:03d}",
                f"客户{index}",
                "男" if index % 2 else "女",
                1985 + index % 10,
                f"1380000{index:04d}",
                cities[(index - 1) % len(cities)],
                f"ID{310100198500000000 + index}",
                "Customer",
            ]
        )
    return customers


def build_accounts() -> list[list[object]]:
    rows: list[list[object]] = []
    balances = [1500.0, 3200.0, 800.0, 10000.0, 5600.0, 420.0, 7600.0, 2800.0, 9100.0, 6400.0, 1200.0, 4500.0]
    for index, balance in enumerate(balances, start=1):
        rows.append(
            [
                f"ACC{index:03d}",
                f"CUST{index:03d}",
                "现金账户" if index % 2 else "自动扣款账户",
                balance,
                "CNY",
                "ACTIVE",
                "Account",
            ]
        )
    return rows


def build_policies() -> list[list[object]]:
    today = date(2026, 4, 19)
    product_ids = ["PROD001", "PROD002", "PROD003", "PROD004", "PROD005", "PROD006"]
    statuses = ["IN_FORCE", "IN_FORCE", "IN_FORCE", "PENDING_RENEWAL", "LAPSED", "IN_FORCE"]
    rows: list[list[object]] = []
    for index in range(1, 19):
        product_id = product_ids[(index - 1) % len(product_ids)]
        start_date = today - timedelta(days=30 * (index + 6))
        end_date = start_date + timedelta(days=365 if product_id != "PROD006" else 365 * 15)
        rows.append(
            [
                f"POL{index:03d}",
                f"CUST{((index - 1) % 12) + 1:03d}",
                product_id,
                statuses[(index - 1) % len(statuses)],
                start_date.isoformat(),
                end_date.isoformat(),
                100000 + index * 50000,
                "MONTHLY" if index % 3 else "YEARLY",
                "Policy",
            ]
        )
    return rows


def build_premiums() -> list[list[object]]:
    today = date(2026, 4, 19)
    amounts = [280.0, 430.0, 220.0, 35.0, 410.0, 1000.0]
    rows: list[list[object]] = []
    for index in range(1, 19):
        amount = amounts[(index - 1) % len(amounts)]
        rows.append(
            [
                f"PREM{index:03d}",
                f"POL{index:03d}",
                f"2026-{(index % 12) + 1:02d}-15",
                amount,
                "UNPAID" if index % 4 else "PAID",
                today.replace(day=15).isoformat(),
                "PremiumSchedule",
            ]
        )
    return rows


def build_claims() -> list[list[object]]:
    rows: list[list[object]] = []
    for index in range(1, 9):
        rows.append(
            [
                f"CLM{index:03d}",
                f"POL{index:03d}",
                f"CUST{((index - 1) % 12) + 1:03d}",
                "住院理赔" if index % 2 else "门诊理赔",
                1200.0 + index * 650,
                ["SUBMITTED", "UNDER_REVIEW", "APPROVED", "REJECTED"][index % 4],
                f"2026-0{((index - 1) % 9) + 1}-08",
                "Claim",
            ]
        )
    return rows


def build_relationships() -> dict[str, list[list[object]]]:
    company_offer = [
        ["COMP001", "PROD001", "OFFERS"],
        ["COMP001", "PROD004", "OFFERS"],
        ["COMP002", "PROD002", "OFFERS"],
        ["COMP002", "PROD005", "OFFERS"],
        ["COMP003", "PROD003", "OFFERS"],
        ["COMP003", "PROD006", "OFFERS"],
    ]
    product_category = [
        ["PROD001", "CAT001", "BELONGS_TO"],
        ["PROD002", "CAT002", "BELONGS_TO"],
        ["PROD003", "CAT003", "BELONGS_TO"],
        ["PROD004", "CAT004", "BELONGS_TO"],
        ["PROD005", "CAT005", "BELONGS_TO"],
        ["PROD006", "CAT006", "BELONGS_TO"],
    ]
    customer_account = [[f"CUST{i:03d}", f"ACC{i:03d}", "HAS_ACCOUNT"] for i in range(1, 13)]
    customer_policy = [[f"CUST{((i - 1) % 12) + 1:03d}", f"POL{i:03d}", "OWNS"] for i in range(1, 19)]
    policy_product = [[f"POL{i:03d}", build_policies()[i - 1][2], "BASED_ON"] for i in range(1, 19)]
    policy_premium = [[f"POL{i:03d}", f"PREM{i:03d}", "HAS_PREMIUM"] for i in range(1, 19)]
    account_policy = [[f"ACC{((i - 1) % 12) + 1:03d}", f"POL{i:03d}", "PAYS_FOR"] for i in range(1, 19)]
    customer_claim = [[f"CUST{((i - 1) % 12) + 1:03d}", f"CLM{i:03d}", "FILED"] for i in range(1, 9)]
    claim_policy = [[f"CLM{i:03d}", f"POL{i:03d}", "FOR_POLICY"] for i in range(1, 9)]
    return {
        "company_offers_product.csv": company_offer,
        "product_belongs_category.csv": product_category,
        "customer_has_account.csv": customer_account,
        "customer_owns_policy.csv": customer_policy,
        "policy_based_on_product.csv": policy_product,
        "policy_has_premium.csv": policy_premium,
        "account_pays_for_policy.csv": account_policy,
        "customer_filed_claim.csv": customer_claim,
        "claim_for_policy.csv": claim_policy,
    }


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    company_rows = build_companies()
    category_rows = build_categories()
    product_rows = build_products()
    customer_rows = build_customers()
    account_rows = build_accounts()
    policy_rows = build_policies()
    premium_rows = build_premiums()
    claim_rows = build_claims()

    node_specs = [
        (
            "保险公司.csv",
            "companies.csv",
            ["company_id:ID(Company-ID)", "name", "short_name", "license_no", "service_hotline", "founded_year:int", "company_type", ":LABEL"],
            company_rows,
        ),
        (
            "保险类别.csv",
            "categories.csv",
            ["category_id:ID(Category-ID)", "name", "description", ":LABEL"],
            category_rows,
        ),
        (
            "保险产品.csv",
            "products.csv",
            ["product_id:ID(Product-ID)", "name", "product_type", "coverage_period", "annual_premium:float", "summary", ":LABEL"],
            product_rows,
        ),
        (
            "用户.csv",
            "customers.csv",
            ["customer_id:ID(Customer-ID)", "name", "gender", "birth_year:int", "phone", "city", "id_no", ":LABEL"],
            customer_rows,
        ),
        (
            "账户.csv",
            "accounts.csv",
            ["account_id:ID(Account-ID)", "customer_ref", "account_type", "balance:float", "currency", "status", ":LABEL"],
            account_rows,
        ),
        (
            "保单.csv",
            "policies.csv",
            ["policy_id:ID(Policy-ID)", "customer_ref", "product_ref", "status", "start_date:date", "expiry_date:date", "coverage_amount:int", "payment_frequency", ":LABEL"],
            policy_rows,
        ),
        (
            "保费计划.csv",
            "premium_schedules.csv",
            ["premium_id:ID(Premium-ID)", "policy_ref", "next_due_date:date", "amount:float", "payment_status", "last_paid_date:date", ":LABEL"],
            premium_rows,
        ),
        (
            "理赔.csv",
            "claims.csv",
            ["claim_id:ID(Claim-ID)", "policy_ref", "customer_ref", "claim_type", "claim_amount:float", "claim_status", "submitted_at:date", ":LABEL"],
            claim_rows,
        ),
    ]

    for zh_name, en_name, header, rows in node_specs:
        write_csv(OUTPUT_DIR / zh_name, header, rows)
        write_csv(OUTPUT_DIR / en_name, header, rows)
    relationship_headers = {
        "company_offers_product.csv": [":START_ID(Company-ID)", ":END_ID(Product-ID)", ":TYPE"],
        "product_belongs_category.csv": [":START_ID(Product-ID)", ":END_ID(Category-ID)", ":TYPE"],
        "customer_has_account.csv": [":START_ID(Customer-ID)", ":END_ID(Account-ID)", ":TYPE"],
        "customer_owns_policy.csv": [":START_ID(Customer-ID)", ":END_ID(Policy-ID)", ":TYPE"],
        "policy_based_on_product.csv": [":START_ID(Policy-ID)", ":END_ID(Product-ID)", ":TYPE"],
        "policy_has_premium.csv": [":START_ID(Policy-ID)", ":END_ID(Premium-ID)", ":TYPE"],
        "account_pays_for_policy.csv": [":START_ID(Account-ID)", ":END_ID(Policy-ID)", ":TYPE"],
        "customer_filed_claim.csv": [":START_ID(Customer-ID)", ":END_ID(Claim-ID)", ":TYPE"],
        "claim_for_policy.csv": [":START_ID(Claim-ID)", ":END_ID(Policy-ID)", ":TYPE"],
    }
    for file_name, rows in build_relationships().items():
        write_csv(OUTPUT_DIR / file_name, relationship_headers[file_name], rows)

    print(f"已生成示例数据到: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
