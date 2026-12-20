
# PriceWise - Smart Price Comparison System

## Python Data Collection and Price Analysis Module

**Course:** COMP303 - Advanced Python Programming  
**University:** Yeditepe University  
**Team Role:** Member 4 - Data Collection and Price Analysis

## 1. Project Overview

This module is responsible for collecting, cleaning,
matching and analyzing product data for the PriceWise
Smart Price Comparison System.

It provides a modular Python service that can be
integrated with a FastAPI backend and a MySQL database.

## 2. Individual Responsibilities

- Web scraping
- External API integration
- Product and price data collection
- Data cleaning and normalization
- Multithreading
- Product matching algorithms
- Price comparison
- Historical price analysis
- Backend integration interface
- Testing and documentation

## 3. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Requests | HTTP requests |
| BeautifulSoup4 | HTML parsing and web scraping |
| SerpApi | Google Shopping data collection |
| Pandas | Historical price analysis |
| ThreadPoolExecutor | Concurrent data collection |
| Decimal | Financial calculations |
| Difflib | Text similarity calculation |
| Regular Expressions | Product specification extraction |
| Python-dotenv | Environment variable management |
| Dataclasses | Structured product models |
| JSON | Backend-compatible data exchange |

## 4. Project Structure

```text
scraper/
├── models/
│   ├── __init__.py
│   ├── product.py
│   └── price_record.py
├── providers/
│   ├── __init__.py
│   ├── base_provider.py
│   ├── shopping_provider.py
│   ├── scraping_provider.py
│   └── demo_provider.py
├── services/
│   ├── __init__.py
│   ├── data_collector.py
│   ├── data_cleaner.py
│   ├── product_matcher.py
│   ├── advanced_matcher.py
│   ├── price_analyzer.py
│   ├── history_analyzer.py
│   └── comparison_service.py
├── tests/
├── __init__.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## 5. System Architecture

```text
React Frontend
       |
FastAPI Backend
       |
PriceComparisonService
       |
       +-- DataCollector
       |      +-- ShoppingProvider
       |
       +-- DataCleaner
       +-- AdvancedProductMatcher
       +-- PriceAnalyzer
       +-- HistoryAnalyzer
```

ScrapingProvider and DemoProvider are used for
educational scraping and concurrency tests.

The backend is responsible for database communication
and exposing the service through API endpoints.

## 6. Main Features

### 6.1 Web Scraping

The ScrapingProvider uses Requests and BeautifulSoup
to extract product information from Books to Scrape,
an educational web scraping website.

Extracted information includes:

- Product name
- Price
- Currency
- Store name
- Product URL
- Image URL

### 6.2 External API Integration

The ShoppingProvider retrieves product listings
through the SerpApi Google Shopping API.

API credentials are stored in environment variables
and are not included in the repository.

### 6.3 Multithreading

The DataCollector uses ThreadPoolExecutor to execute
independent provider requests concurrently.

Controlled benchmark results:

| Execution Method | Duration |
|---|---:|
| Sequential | 9.00 seconds |
| Parallel | 4.00 seconds |
| Speedup | 2.25x |
| Execution Time Reduction | 55.55% |

This benchmark uses simulated provider delays.

An additional live network test successfully collected
41 results from two independent internet sources:

- Books to Scrape: 1 result
- SerpApi: 40 results

### 6.4 Data Cleaning

The DataCleaner normalizes product names, store names
and Turkish price formats.

It also identifies:

- Invalid prices
- Accessories
- Rental listings
- Used products
- Refurbished products
- Unknown product conditions

Decimal is used for price calculations.

### 6.5 Product Matching

The matching algorithm combines rule-based matching
with fuzzy text similarity.

Similarity score:

```text
Similarity = 0.70 * Token Score
           + 0.30 * Sequence Score
```

The algorithm also validates product specifications
before accepting a match.

Supported product families:

| Product Family | Specification Checks |
|---|---|
| Apple iPhone | Model, variant, storage |
| Samsung Galaxy | Model, variant, storage |
| NVIDIA RTX | GPU model, variant, memory |
| Apple MacBook | Model, chip, RAM, SSD |
| PlayStation | Model, edition, storage |

Matching results are classified into four groups:

- Matched
- Rejected
- Uncertain
- Separate

Used and refurbished products are excluded from
new-product price comparisons.

### 6.6 Price Comparison

The PriceAnalyzer calculates:

- Minimum price
- Maximum price
- Average price
- Median price
- Price difference
- Potential savings percentage
- Number of stores
- Price-ranked product listings

Duplicate listings are filtered before analysis.

### 6.7 Historical Price Analysis

The HistoryAnalyzer uses Pandas to analyze
historical price records.

Supported calculations:

- Historical minimum and maximum
- Historical average and median
- Price change
- Percentage change
- Moving average
- Price trend detection
- Current price evaluation

Historical records must belong to the same listing.

### 6.8 Backend Integration Interface

PriceComparisonService combines data collection,
cleaning, matching and price analysis into a single
service interface.

Product objects, Decimal values and datetime objects
are converted into JSON-compatible data structures.

## 7. Installation

Python 3.10 or newer is required.

From the repository root, install the dependencies:

```bash
python -m pip install -r scraper/requirements.txt
```

Create a local .env file using the provided
.env.example template.

```env
SERPAPI_KEY=your_api_key_here
```

A valid SerpApi API key is required for live
shopping searches.

Never commit the real .env file.

## 8. Usage

### Product Search

```python
from scraper.services.comparison_service import (
    PriceComparisonService
)

service = PriceComparisonService()

result = service.search("iPhone 16 128 GB")

print(result)
```

### Historical Price Analysis

```python
records = [
    {
        "recorded_at": "2026-12-14",
        "price": 71000
    },
    {
        "recorded_at": "2026-12-15",
        "price": 68000
    },
    {
        "recorded_at": "2026-12-16",
        "price": 65000
    }
]

result = service.analyze_history(records)

print(result)
```

## 9. Testing

Run the product matching tests from the repository root:

```bash
python -m scraper.tests.test_advanced_matcher
```

Run the concurrency benchmark:

```bash
python -m scraper.tests.test_threading
```

Run the multi-source collection test:

```bash
python -m scraper.tests.test_sources
```

Run the complete service test:

```bash
python -m scraper.tests.test_comparison_service
```

### Product Matching Test Results

| Metric | Result |
|---|---:|
| Total Test Cases | 30 |
| Passed | 30 |
| Failed | 0 |
| Test Pass Rate | 100% |

The pass rate applies only to the defined test cases.
It does not represent general real-world accuracy.

### Example Price Comparison Result

Search query: iPhone 16 128 GB

| Metric | Result |
|---|---:|
| Collected Listings | 40 |
| Matched Listings | 3 |
| Rejected Listings | 15 |
| Uncertain Listings | 19 |
| Separate Listings | 3 |
| Minimum Price | 65,000 TRY |
| Maximum Price | 79,000 TRY |
| Average Price | 72,333 TRY |
| Median Price | 72,999 TRY |
| Price Difference | 14,000 TRY |
| Potential Savings | 17.72% |

Live API results may change over time.

## 10. Programming Concepts

This module demonstrates the following advanced
Python programming concepts:

- Object-Oriented Programming
- Inheritance
- Abstraction
- Polymorphism
- Encapsulation
- Composition
- Abstract Base Classes
- Dataclasses
- Multithreading
- Exception Handling
- Regular Expressions
- Recursion
- JSON Serialization
- Data Analysis
- Modular Programming

## 11. Limitations

- Books to Scrape is an educational data source.
- Live shopping searches depend on SerpApi availability
  and API request limits.
- Product matching supports selected product families.
- Product condition is inferred from listing text.
- Prices and stock availability are not independently
  verified with individual merchants.
- Product URLs may redirect to Google Shopping rather
  than directly to merchant websites.
- Product matching does not guarantee identical SKUs.
- Historical price analysis has been tested using
  sample data.
- API failures may currently appear as empty results.
- Full FastAPI and MySQL integration requires
  verification with the other team modules.

## 12. Development Status

- [x] Web scraping
- [x] External API integration
- [x] Modular provider architecture
- [x] Data cleaning
- [x] Multithreading
- [x] Product matching
- [x] Price comparison
- [x] Historical price analysis
- [x] JSON-compatible service interface
- [x] Individual module testing
- [ ] Full application integration

## 13. Educational Purpose

This project was developed as part of the COMP303
Advanced Python Programming course at Yeditepe University.

It demonstrates Python programming, concurrent data
collection, product matching and price analysis
within a collaborative software development project.

## 14. Database and Backend Integration

The scraper module integrates with the MySQL database and FastAPI backend using the team's existing repository functions.

### Usage

Preview catalog search results:

`python -m scraper.run_sync`

Synchronize matched listings with the database:

`python -m scraper.run_sync --apply`

Synchronize a specific catalog product:

`python -m scraper.run_sync --product-id 2 --apply`

MySQL connection settings and TCP_SHARED_SECRET must be configured locally. The backend TCP server must be running for price-change notifications.

### Integration Test Results

- Catalog records successfully retrieved from MySQL.
- Listing insertion successfully tested.
- Existing listing price successfully updated from 52,000 TRY to 51,000 TRY using simulated test data.
- TCP price_updated event successfully accepted.
- Backend worker successfully processed the event.

### Limitations

Only matching listings from registered stores are synchronized. Live API results may vary, and product condition and stock availability are not independently verified. The integration write and notification tests used simulated listing data.
