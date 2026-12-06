import asyncio

import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy import func, select, table, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.clickhouse.functions import histogram
from config import CLICKHOUSE_URL


async def main():
    bins = 50
    tbl = table("yellow_tripdata_anomalies", schema="nyc_taxi")

    clickhouse_engine = create_async_engine(CLICKHOUSE_URL, pool_pre_ping=True)

    async with clickhouse_engine.connect() as connection:
        hist = func.arrayJoin(histogram(bins)(text("anomaly_score")))

        range_start = func.tupleElement(hist, 1).label("range_start")
        range_end = func.tupleElement(hist, 2).label("range_end")
        items_count = func.tupleElement(hist, 3).label("items_count")

        stmt = select(range_start, range_end, items_count).select_from(tbl)

        frame = await connection.run_sync(
            lambda sync_conn: pd.read_sql(stmt, sync_conn)
        )

        x = frame["range_start"]
        widths = frame["range_end"] - x
        height = frame["items_count"]

        plt.figure(figsize=(10, 5))
        plt.bar(
            x=x,
            height=height,
            width=widths,
            align="edge",
            edgecolor="black",
            alpha=0.75,
        )

        plt.title("Гистограмма anomaly_score")
        plt.xlabel("Значение")
        plt.ylabel("Частота")
        plt.tight_layout()
        plt.show()

    await clickhouse_engine.dispose()


asyncio.run(main())
