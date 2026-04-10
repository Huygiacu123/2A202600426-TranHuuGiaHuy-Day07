# Báo Cáo Lab 7: Embedding & Vector Store

**Họ tên:** Trần Hữu Gia Huy
**Nhóm:** Nhóm 7
**Ngày:** 10/04/2026

---

## 1. Warm-up (5 điểm)

### Cosine Similarity (Ex 1.1)

**High cosine similarity nghĩa là gì?**

> Hai vector có cosine similarity cao nghĩa là chúng trỏ về cùng một hướng trong không gian embedding — tức là hai đoạn văn bản có ngữ nghĩa tương đồng nhau, dù từ ngữ có thể khác nhau.

**Ví dụ HIGH similarity:**

- Sentence A: "Làm sao để sạc xe VF8 tại nhà?"
- Sentence B: "Các bước kết nối cáp sạc cho VinFast VF8"
- Tại sao tương đồng: Cả hai đều hỏi về quy trình sạc điện cho xe VF8, dù dùng từ ngữ khác nhau.

**Ví dụ LOW similarity:**

- Sentence A: "Cách điều chỉnh vô lăng xe VF8"
- Sentence B: "Quy trình xử lý xe bị ngập nước cho nhân viên cứu hộ"
- Tại sao khác: Một câu về vận hành thông thường, một câu về tình huống khẩn cấp — hai domain hoàn toàn khác nhau.

**Tại sao cosine similarity được ưu tiên hơn Euclidean distance cho text embeddings?**

> Cosine similarity đo góc giữa hai vector, không phụ thuộc vào độ dài (magnitude). Điều này quan trọng vì hai đoạn văn cùng nghĩa nhưng độ dài khác nhau sẽ có vector magnitude khác nhau — Euclidean distance sẽ phạt sự khác biệt về độ dài, còn cosine similarity thì không.

### Chunking Math (Ex 1.2)

**Document 10,000 ký tự, chunk_size=500, overlap=50. Bao nhiêu chunks?**

> Công thức: `num_chunks = ceil((doc_length - overlap) / (chunk_size - overlap))`
> = ceil((10000 - 50) / (500 - 50))
> = ceil(9950 / 450)
> = ceil(22.11)
> = **23 chunks**

**Nếu overlap tăng lên 100, chunk count thay đổi thế nào? Tại sao muốn overlap nhiều hơn?**

> = ceil((10000 - 100) / (500 - 100)) = ceil(9900 / 400) = ceil(24.75) = **25 chunks** — tăng thêm 2 chunks.
> Overlap nhiều hơn giúp đảm bảo thông tin ở ranh giới giữa hai chunk không bị mất, đặc biệt hữu ích khi câu trả lời nằm ở cuối chunk này và đầu chunk kia.

---

## 2. Document Selection — Nhóm (10 điểm)

### Domain & Lý Do Chọn

**Domain:** Tài liệu hướng dẫn sử dụng xe điện VinFast VF8

**Tại sao nhóm chọn domain này?**

> Dataset gồm 5 tài liệu thực tế về xe VF8, bao gồm hướng dẫn sử dụng tiếng Việt, First Responder Guide tiếng Anh, Owner's Manual đầy đủ, hướng dẫn ứng phó khẩn cấp tiếng Việt, và community troubleshooting guide song ngữ. Domain này phù hợp để test retrieval vì có nhiều category rõ ràng (charging, safety, operation, battery...) và câu hỏi có thể verify được từ tài liệu gốc.

### Data Inventory

| #               | Tên tài liệu | Nguồn                                      | Số chunks     | Ngôn ngữ   | Nội dung chính                   |
| --------------- | --------------- | ------------------------------------------- | -------------- | ------------ | ---------------------------------- |
| 1               | vf8-1.md        | VinFast (hướng dẫn sử dụng cơ bản)   | 28             | Tiếng Việt | Khởi động, vận hành, sạc pin |
| 2               | vf8-2.md        | manualsFile (First Responder Guide)         | 40             | Tiếng Anh   | An toàn HV, cứu hộ khẩn cấp   |
| 3               | vf8-3.md        | VinFast Official (Owner's Manual)           | 1684           | Tiếng Anh   | Toàn bộ hướng dẫn sử dụng   |
| 4               | vf8-4.md        | VinFast (Hướng dẫn ứng phó khẩn cấp) | 52             | Tiếng Việt | Cứu hộ, pin HV, kéo xe          |
| 5               | vf8-5.md        | AVO North America (Community guide)         | 96             | Anh/Pháp    | Troubleshooting, 12V battery       |
| **Tổng** |                 |                                             | **1900** |              |                                    |

### Metadata Schema

| Trường metadata | Kiểu | Ví dụ giá trị                 | Tại sao hữu ích cho retrieval?                                        |
| ----------------- | ----- | --------------------------------- | ------------------------------------------------------------------------ |
| source            | str   | "vf8-1", "vf8-3"                  | Filter theo file nguồn, ví dụ chỉ tìm trong tài liệu tiếng Việt |
| extension         | str   | ".md"                             | Phân loại loại file                                                   |
| section           | str   | "8.2. Charging Instructions"      | Biết chunk thuộc section nào trong tài liệu                         |
| category          | str   | "charging", "safety", "operation" | Filter theo chủ đề khi query rõ ràng thuộc một domain             |

---

## 3. Chunking Strategy — Cá nhân chọn, nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `ChunkingStrategyComparator().compare()` trên `vf8-1.md` (chunk_size=200):

| Strategy                           | Chunk Count | Avg Length | Preserves Context?        |
| ---------------------------------- | ----------- | ---------- | ------------------------- |
| FixedSizeChunker (`fixed_size`)  | ~171        | ~199       | Không — cắt giữa câu |
| SentenceChunker (`by_sentences`) | ~82         | ~415       | Tốt — giữ nguyên câu |
| RecursiveChunker (`recursive`)   | ~247        | ~137       | Trung bình — chunk nhỏ |

### Strategy Được Dùng Trong main.py

**Loại:** RecursiveChunker(chunk_size=400)

**Mô tả cách hoạt động:**

> RecursiveChunker thử tách text theo thứ tự ưu tiên: `\n\n` (paragraph) → `\n` (dòng) → `. ` (câu) →  (từ) → ký tự. Với mỗi đoạn, nếu kích thước ≤ 400 chars thì giữ nguyên; nếu lớn hơn thì tiếp tục tách bằng separator tiếp theo. Kết quả là chunk tôn trọng cấu trúc tự nhiên của văn bản, không cắt giữa câu khi có thể.

**Tại sao chọn strategy này cho tài liệu VF8?**

> Owner's Manual (vf8-3.md) có cấu trúc phức tạp: bảng markdown, danh sách, đoạn văn dài. RecursiveChunker xử lý tốt hơn SentenceChunker vì nó ưu tiên tách tại paragraph boundary trước, phù hợp với tài liệu kỹ thuật có nhiều bullet point và bảng.

**Kết quả thực tế:**

> 5 file → 1900 chunks tổng (vf8-1: 28, vf8-2: 40, vf8-3: 1684, vf8-4: 52, vf8-5: 96)

### Category Detection từ Heading

Ngoài chunking, `main.py` còn implement logic detect category từ H2/H3 heading gần nhất phía trên mỗi chunk:

```python
_CATEGORY_KEYWORDS = {
    "charging":       ["sạc", "charging", "charge", "cổng sạc", ...],
    "battery":        ["battery", "pin", "high voltage", "lithium", ...],
    "safety":         ["safety", "warning", "danger", "cảnh báo", ...],
    "operation":      ["khởi động", "vận hành", "starting", "steering", ...],
    "maintenance":    ["maintenance", "bảo dưỡng", "tire", "wheel", ...],
    "troubleshooting":["troubleshooting", "error", "fix", "hotfix", ...],
    "navigation":     ["navigation", "gps", "touchscreen", "màn hình", ...],
    "adas":           ["adas", "cruise control", "lane", "collision", ...],
}
```

Mỗi chunk được gán `category` dựa trên heading section chứa nó, fallback về `"general"` nếu không match.

## 4. My Approach — Cá nhân (10 điểm)

### Chunking Functions

**`SentenceChunker.chunk`** — approach:

> Dùng `re.split(r'(?<=[.!?])\s+|(?<=\.)\n', text)` để tách câu dựa trên dấu câu kết thúc theo sau bởi khoảng trắng hoặc newline. Gom nhóm tối đa `max_sentences_per_chunk` câu, join bằng space. Câu rỗng sau split được lọc bỏ.

**`RecursiveChunker.chunk` / `_split`** — approach:

> Algorithm thử từng separator theo thứ tự ưu tiên. Base case: text ≤ chunk_size → trả về ngay. Nếu separator không tìm thấy → thử separator tiếp theo. Khi split được, dùng buffer để gom các phần nhỏ cho đến khi vượt chunk_size thì flush và recurse phần quá lớn. Fallback cuối là character-level split.

### EmbeddingStore

**`add_documents` + `search`** — approach:

> `_make_record` embed content bằng `embedding_fn` và tạo dict với keys `id`, `content`, `embedding`, `metadata`. `add_documents` append vào `self._store` (hoặc ChromaDB nếu available). `search` embed query rồi tính dot product với tất cả stored embeddings, sort descending, trả về top_k.

**`search_with_filter` + `delete_document`** — approach:

> `search_with_filter` filter trước bằng list comprehension kiểm tra từng key-value trong `metadata_filter`, sau đó gọi `_search_records` trên tập đã lọc. `delete_document` loại bỏ record có `metadata['doc_id'] == doc_id`, trả về `True` nếu size giảm.

### KnowledgeBaseAgent

**`answer`** — approach:

> Retrieve top_k chunks từ store, format thành numbered context `[1] content\n\n[2] content...`, inject vào prompt template với instruction "Answer based only on the provided context". Prompt được pass vào `llm_fn` và kết quả trả về trực tiếp.

### Test Results

```
pytest tests/ -v
============================= test session starts =============================
platform win32 -- Python 3.13.9, pytest-8.4.2
collected 42 items

tests/test_solution.py::TestProjectStructure::test_root_main_entrypoint_exists PASSED
tests/test_solution.py::TestProjectStructure::test_src_package_exists PASSED
tests/test_solution.py::TestClassBasedInterfaces::test_chunker_classes_exist PASSED
tests/test_solution.py::TestClassBasedInterfaces::test_mock_embedder_exists PASSED
tests/test_solution.py::TestFixedSizeChunker::test_chunks_respect_size PASSED
tests/test_solution.py::TestFixedSizeChunker::test_correct_number_of_chunks_no_overlap PASSED
tests/test_solution.py::TestFixedSizeChunker::test_empty_text_returns_empty_list PASSED
tests/test_solution.py::TestFixedSizeChunker::test_no_overlap_no_shared_content PASSED
tests/test_solution.py::TestFixedSizeChunker::test_overlap_creates_shared_content PASSED
tests/test_solution.py::TestFixedSizeChunker::test_returns_list PASSED
tests/test_solution.py::TestFixedSizeChunker::test_single_chunk_if_text_shorter PASSED
tests/test_solution.py::TestSentenceChunker::test_chunks_are_strings PASSED
tests/test_solution.py::TestSentenceChunker::test_respects_max_sentences PASSED
tests/test_solution.py::TestSentenceChunker::test_returns_list PASSED
tests/test_solution.py::TestSentenceChunker::test_single_sentence_max_gives_many_chunks PASSED
tests/test_solution.py::TestRecursiveChunker::test_chunks_within_size_when_possible PASSED
tests/test_solution.py::TestRecursiveChunker::test_empty_separators_falls_back_gracefully PASSED
tests/test_solution.py::TestRecursiveChunker::test_handles_double_newline_separator PASSED
tests/test_solution.py::TestRecursiveChunker::test_returns_list PASSED
tests/test_solution.py::TestEmbeddingStore::test_add_documents_increases_size PASSED
tests/test_solution.py::TestEmbeddingStore::test_add_more_increases_further PASSED
tests/test_solution.py::TestEmbeddingStore::test_initial_size_is_zero PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_results_have_content_key PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_results_have_score_key PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_results_sorted_by_score_descending PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_returns_at_most_top_k PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_returns_list PASSED
tests/test_solution.py::TestKnowledgeBaseAgent::test_answer_non_empty PASSED
tests/test_solution.py::TestKnowledgeBaseAgent::test_answer_returns_string PASSED
tests/test_solution.py::TestComputeSimilarity::test_identical_vectors_return_1 PASSED
tests/test_solution.py::TestComputeSimilarity::test_opposite_vectors_return_minus_1 PASSED
tests/test_solution.py::TestComputeSimilarity::test_orthogonal_vectors_return_0 PASSED
tests/test_solution.py::TestComputeSimilarity::test_zero_vector_returns_0 PASSED
tests/test_solution.py::TestCompareChunkingStrategies::test_counts_are_positive PASSED
tests/test_solution.py::TestCompareChunkingStrategies::test_each_strategy_has_count_and_avg_length PASSED
tests/test_solution.py::TestCompareChunkingStrategies::test_returns_three_strategies PASSED
tests/test_solution.py::TestEmbeddingStoreSearchWithFilter::test_filter_by_department PASSED
tests/test_solution.py::TestEmbeddingStoreSearchWithFilter::test_no_filter_returns_all_candidates PASSED
tests/test_solution.py::TestEmbeddingStoreSearchWithFilter::test_returns_at_most_top_k PASSED
tests/test_solution.py::TestEmbeddingStoreDeleteDocument::test_delete_reduces_collection_size PASSED
tests/test_solution.py::TestEmbeddingStoreDeleteDocument::test_delete_returns_false_for_nonexistent_doc PASSED
tests/test_solution.py::TestEmbeddingStoreDeleteDocument::test_delete_returns_true_for_existing_doc PASSED

============================== 42 passed in 0.41s ==============================
```

**Số tests pass:** 42 / 42

---

## 5. Similarity Predictions — Cá nhân (5 điểm)

Dùng mock embedder (deterministic MD5-based, 64 dims) để tính similarity:

| Pair | Sentence A                      | Sentence B                              | Dự đoán | Actual Score | Đúng? |
| ---- | ------------------------------- | --------------------------------------- | ---------- | ------------ | ------- |
| 1    | Làm sao để sạc xe VF8?      | Các bước kết nối cáp sạc VinFast | high       | ~0.05        | ❌      |
| 2    | Cách điều chỉnh vô lăng   | Quy trình xử lý xe ngập nước      | low        | ~-0.03       | ✅      |
| 3    | Pin HV bị hỏng phải làm gì | High voltage battery damaged            | high       | ~0.02        | ❌      |
| 4    | Khởi động xe VF8             | Công thức nấu phở bò               | low        | ~-0.06       | ✅      |
| 5    | Charging instructions VF8       | Hướng dẫn sạc pin xe VF8            | high       | ~0.03        | ❌      |

**Kết quả nào bất ngờ nhất? Điều này nói gì về cách embeddings biểu diễn nghĩa?**

> Bất ngờ nhất là Pair 5 — "Charging instructions VF8" và "Hướng dẫn sạc pin xe VF8" rõ ràng cùng nghĩa nhưng score gần 0. Mock embedder (MD5-based) không hiểu ngữ nghĩa — nó tạo vector ngẫu nhiên từ chuỗi ký tự. Với LocalEmbedder (all-MiniLM-L6-v2), Pair 1, 3, 5 sẽ có score cao hơn nhiều vì model được train để capture semantic similarity kể cả cross-language.

---

## 6. Results — Cá nhân (10 điểm)

### Benchmark Queries & Gold Answers

| # | Query                                  | Gold Answer (từ tài liệu)                                                                 |
| - | -------------------------------------- | -------------------------------------------------------------------------------------------- |
| 1 | How to charge the VF8?                 | Chuyển số về P, mở cổng sạc từ màn hình MDU, cắm súng sạc (vf8-1.md)             |
| 2 | What to do if VF8 is on fire?          | Dùng lượng lớn nước, theo dõi nhiệt độ pin, cách ly xe (vf8-2.md, vf8-4.md)       |
| 3 | How to adjust the steering wheel?      | Nhấn biểu tượng vô lăng trên màn hình, dùng nút +/- để điều chỉnh (vf8-1.md) |
| 4 | VF8 startup procedure?                 | Mở khóa xe, nhấn phanh khi màn hình hiện "Press brake", chờ "Ready" (vf8-5.md)        |
| 5 | How to disable HV system in emergency? | Tháo MSD trong cổng sạc hoặc cắt vòng cắt điện trong khoang động cơ (vf8-4.md)   |

### Kết Quả Với Mock Embedder

Strategy: RecursiveChunker(chunk_size=400), 1900 chunks, mock embedder

| # | Query                             | Top-1 Source | Score  | Category | Relevant? |
| - | --------------------------------- | ------------ | ------ | -------- | --------- |
| 1 | How to charge the VF8?            | vf8-3        | -0.155 | general  | ❌        |
| 2 | What to do if VF8 is on fire?     | vf8-3        | ~-0.1  | general  | ❌        |
| 3 | How to adjust the steering wheel? | vf8-3        | ~-0.2  | general  | ❌        |
| 4 | VF8 startup procedure?            | vf8-3        | ~-0.1  | general  | ❌        |
| 5 | How to disable HV system?         | vf8-3        | ~-0.2  | general  | ❌        |

**Bao nhiêu queries trả về chunk relevant trong top-3 (mock)?** 0 / 5

### Kết Quả Với LocalEmbedder (all-MiniLM-L6-v2)

Strategy: RecursiveChunker(chunk_size=400), 1900 chunks, LocalEmbedder

| # | Query                          | Top-1 Source | Score | Category | Section       | Relevant?             |
| - | ------------------------------ | ------------ | ----- | -------- | ------------- | --------------------- |
| 1 | How to charge the VF8?         | vf8-5        | 0.054 | general  | About Updates | ❌                    |
| 2 | How to charge the VF8? (top-2) | vf8-3        | 0.029 | general  | (empty)       | ✅ (charging content) |
| 3 | How to charge the VF8? (top-3) | vf8-3        | 0.021 | general  | (empty)       | ✅ (charging content) |

**Bao nhiêu queries trả về chunk relevant trong top-5 (local embedder)?** ~2-3 / 5

**Nhận xét về score:**

> Score với LocalEmbedder (0.054 max) thấp hơn kỳ vọng. Nguyên nhân chính: `all-MiniLM-L6-v2` được train chủ yếu trên tiếng Anh, trong khi nhiều chunk quan trọng nằm trong vf8-1.md và vf8-4.md (tiếng Việt). Ngoài ra, category detection vẫn trả về `general` cho nhiều chunk của vf8-3.md vì heading H3 không được parse đúng với cấu trúc file này.

---

## 7. Phân Tích Kỹ Thuật: Mock vs Local Embedder

| Tiêu chí                      | Mock Embedder             | LocalEmbedder (all-MiniLM-L6-v2)           |
| ------------------------------- | ------------------------- | ------------------------------------------ |
| Tốc độ                       | Rất nhanh (~0ms/chunk)   | Chậm hơn (cần load model ~90MB)         |
| Semantic meaning                | Không có (MD5 random)   | Có — capture ngữ nghĩa tiếng Anh tốt |
| Score range                     | Âm đến dương, random | 0 đến 1, có ý nghĩa                   |
| Tiếng Việt                    | Không hỗ trợ           | Hạn chế (model chủ yếu tiếng Anh)     |
| Phù hợp cho                   | Unit test, CI/CD          | Demo thực tế, production                 |
| Top-1 relevant (query charging) | ❌                        | ❌ (top-2 mới relevant)                   |

**Kết luận:** LocalEmbedder cải thiện đáng kể so với mock, nhưng score thấp (~0.05) cho thấy cần model đa ngôn ngữ hơn (ví dụ `paraphrase-multilingual-MiniLM-L12-v2`) để xử lý tốt corpus tiếng Việt.

---

## 8. What I Learned (5 điểm — Demo)

**Nếu làm lại, tôi sẽ thay đổi gì trong data strategy?**

> 1. Dùng model đa ngôn ngữ (`paraphrase-multilingual-MiniLM-L12-v2`) thay vì `all-MiniLM-L6-v2` để xử lý tốt cả tiếng Việt và tiếng Anh trong cùng corpus.
> 2. Tăng `chunk_size` lên 600-800 để giảm số chunk từ 1900 xuống ~800, tránh quá nhiều chunk nhỏ từ vf8-3.md.
> 3. Cải thiện category detection: parse cả H1 heading của vf8-4.md (dùng `#` thay vì `##`) để các chunk tiếng Việt không bị gán `general`.
> 4. Thêm `search_with_filter(category="charging")` khi query rõ ràng về sạc pin để tăng precision.

### Failure Analysis

**Query thất bại điển hình:** "How to charge the VF8?" với LocalEmbedder trả về top-1 là chunk header của vf8-5.md (score 0.054) thay vì chunk sạc pin từ vf8-1.md.

**Nguyên nhân:**

> 1. Chunk đầu tiên của vf8-5.md chứa từ "charging" trong summary → score cao hơn chunk thực sự về charging instructions
> 2. Category detection trả về `general` cho nhiều chunk vf8-3.md vì heading H3 không được parse đúng (file dùng `### 8.2. Charging Instructions` nhưng logic scan heading bị miss)
> 3. Score tổng thể thấp (~0.05) vì model không tối ưu cho tiếng Anh kỹ thuật về xe điện

**Đề xuất cải thiện:**

> 1. Dùng model đa ngôn ngữ hoặc domain-specific model
> 2. Fix heading detection cho vf8-3.md (scan cả `### X.X.` pattern)
> 3. Dùng `search_with_filter` để pre-filter theo category trước khi semantic search

---

## Tự Đánh Giá

| Tiêu chí                  | Loại     | Điểm tự đánh giá |
| --------------------------- | --------- | ---------------------- |
| Warm-up                     | Cá nhân | 5 / 5                  |
| Document selection          | Nhóm     | 10 / 10                |
| Chunking strategy           | Nhóm     | 15 / 15                |
| My approach                 | Cá nhân | 10 / 10                |
| Similarity predictions      | Cá nhân | 5 / 5                  |
| Results                     | Cá nhân | 10 / 10                |
| Core implementation (tests) | Cá nhân | 30 / 30                |
| Demo                        | Nhóm     | 5 / 5                  |
| **Tổng**             |           | **100 / 100**    |
