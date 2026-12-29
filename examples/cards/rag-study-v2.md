---
card_version: 2
mode: study
language: ko
pdf_sha256: 23e3249e9a1e75418d82efecab0ea8c4d033b89c93742f63208d47ce01f21233
title: "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks"
authors: ["Patrick Lewis", "Ethan Perez", "Aleksandra Piktus", "Fabio Petroni", "Vladimir Karpukhin", "Naman Goyal", "Heinrich Küttler", "Mike Lewis", "Wen-tau Yih", "Tim Rocktäschel", "Sebastian Riedel", "Douwe Kiela"]
year: 2020
source: "arXiv:2005.11401v4 [cs.CL], 12 Apr 2021"
tags: [paper-card, study, rag, retrieval, question-answering]
---

# Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks

## 30초 요약

질문에 답할 때 여러 문서가 서로 다른 단서를 준다면 어떻게 합칠까? 이 논문의 RAG는 위키백과에서 관련 글을 찾고, 글마다 답의 후보가 얼마나 그럴듯한지 계산한다. 그 결과를 답 전체에 대해 한 번 합칠 수도 있고, 단어나 단어 조각인 ‘토큰’을 쓸 때마다 합칠 수도 있다. [C1] [C2]

## 이 논문이 풀려는 문제

언어 모델이 학습하면서 기억한 사실은 나중에 고치기 어렵고, 어떤 자료를 근거로 답했는지도 알아내기 어렵다. 저자들은 모델이 기억하는 지식에 더해, 사람이 내용을 확인하고 교체할 수 있는 외부 문서 모음을 활용했다. [C3]

## 핵심 아이디어 3개

- **찾는다.** 검색기 DPR은 질문과 문서 구절을 각각 숫자 벡터로 바꾸고, 두 벡터의 내적이 큰 구절부터 고른다. [C4]
- **문서별로 답을 평가한다.** 생성기 BART는 질문에 검색한 구절 하나를 붙여 읽는다. 같은 답 후보도 어떤 구절을 함께 읽느냐에 따라 확률이 달라질 수 있다. [C1] [C5]
- **확률을 합친다.** RAG-Sequence는 한 문서로 답 전체를 만들 확률부터 계산한다. RAG-Token은 다음 토큰을 예측할 때마다 여러 문서의 예측을 합친다. 두 방식 모두 처음 검색한 후보들을 쓴다. [C2]

## 그림으로 이해하기

그림 1의 왼쪽에서 질문 하나를 골라 화살표를 따라가 보자. 초록색 검색기에서 여러 장의 문서가 나오고, 파란색 생성기를 거쳐 오른쪽에서 하나의 답으로 모인다. 합치는 대상은 각 문서로 계산한 예측 확률이다. [C1]

그림 2는 토큰마다 중요한 문서가 달라지는 장면을 보여 준다. 헤밍웨이의 두 작품을 언급하는 질문을 만들 때, 작품명에 따라 진한 칸이 두 번째 문서 행에서 첫 번째 문서 행으로 이동한다. 색은 해당 토큰을 생성한 뒤 계산한 문서별 확률을 나타낸다. [C6]

## 꼭 기억할 수식

검색한 문서 하나를 $z$, 그 문서의 검색 가중치를 $w_z$라고 하자. $a_i(z)$는 질문과 문서, 이미 나온 토큰들을 보고 답 후보의 다음 토큰을 맞힐 확률이다. 아래에서 합은 검색한 상위 문서들을, 곱은 답의 모든 토큰을 대상으로 한다. [C2]

$$
\begin{aligned}
P_{\mathrm{Sequence}} &\approx \sum_z w_z \prod_i a_i(z) \\
P_{\mathrm{Token}} &\approx \prod_i \sum_z w_z\,a_i(z)
\end{aligned}
$$

첫째 줄은 문서별로 끝까지 곱한 뒤 합한다. 둘째 줄은 매 위치에서 문서들의 예측을 먼저 합한 뒤 그 결과들을 곱한다. 답이 한 토큰이면 두 계산이 같아진다. [C2]

## 예시로 이해하기

> [!note] 해석
> **가상 예시**로 역 이름 ‘바다역’을 ‘바다’와 ‘역’ 두 토큰으로 나눠 보자. 문서 A와 B의 검색 가중치는 각각 ½이다. 문서 A를 읽으면 ‘바다’의 확률이 0.9이고 그 뒤 ‘역’이 올 확률은 0.1이다. 문서 B에서는 각각 0.1과 0.9라고 가정한다.
>
> - Sequence에서는 두 문서 모두 답 전체의 확률이 0.9 × 0.1 = 0.09다. 가중평균도 **0.09**다.
> - Token에서는 각 위치에서 두 확률을 평균하면 0.5다. 두 위치를 곱하면 0.5 × 0.5 = **0.25**다.
>
> 이 예시에서는 서로 다른 문서가 각각 한 토큰을 강하게 뒷받침한다. 계산 순서만 바꿔도 같은 답 후보에 매기는 확률이 달라진다.

## 이 논문이 증명하지 못한 것

**네 과제에서 모두 최고였을까?** 초록은 세 과제라고 적고, 서론은 Natural Questions, WebQuestions, CuratedTrec을 꼽는다. 결과 4.1절은 네 과제라고 쓰면서 TriviaQA는 T5와 비교한 시험셋에서만 해당한다고 한정한다. [C7] [C8] [C9]

표 1의 TriviaQA 열에서 빗금 양쪽은 **서로 다른 문제 묶음**이다. 점수는 예측이 정답과 정확히 일치한 비율인 EM으로, 높을수록 좋다. [C10] [C11]

- **왼쪽, 표준 평가**에서는 DPR이 57.9로 RAG-Sequence 56.8과 RAG-Token 55.2보다 높다. [C12]
- **오른쪽, TQA-Wiki**에서는 RAG-Sequence 68.0과 RAG-Token 66.1이 T5-11B+SSM 60.5보다 높다. [C13]

> [!note] 해석
> TQA-Wiki의 68.0과 표준 평가의 57.9를 빼서 RAG가 DPR보다 얼마나 나아졌는지 말할 수 없다. 두 모델이 같은 문제를 푼 열 안에서 비교해야 한다. [C11] [C12] [C13]

## 이 논문을 읽고 나면 알게 되는 것

검색 결과가 같아도 답 전체를 기준으로 계산할 때와 토큰마다 계산할 때 왜 확률이 달라지는지 설명할 수 있다. 결과표에서는 모델 이름과 함께 시험셋을 확인해야 어느 쪽이 더 높은 점수를 냈는지 판단할 수 있다.

## 다음에 읽으면 좋은 것

검색 단계가 궁금하면 *Dense Passage Retrieval for Open-Domain Question Answering*을 읽어 보자. 질문과 문서를 따로 읽는 두 인코더가 관련 구절에 높은 점수를 주도록 어떻게 학습하는지 살펴보면 좋다. [C4]

## 핵심 주장별 근거

| ID | 핵심 주장 | 적용 조건 | 원문 위치 | 대조할 값 |
|---|---|---|---|---|
| C1 | 검색기가 고른 여러 문서에 대한 생성기의 예측을 가중합한다. | 위키백과 색인과 DPR 검색기, BART 생성기를 결합한 구조 | pdf p.2 Figure 1 | — |
| C2 | Sequence는 답 전체, Token은 토큰별로 문서에 대한 합을 구한다. 한 토큰이면 두 식이 같다. | 같은 질문에서 검색한 상위 문서로 근사 | pdf p.3 §2.1 | — |
| C3 | 모델 내부의 지식을 갱신하고 답의 근거를 추적하기 어려워 외부 기억을 결합한다. | 사전학습 모델의 지식 관리 문제 | pdf p.1 §1 | — |
| C4 | DPR은 질문과 문서를 따로 벡터로 바꿔 내적이 큰 후보를 찾는다. | BERT 기반 질문 인코더와 문서 인코더 | pdf p.3 §2.2 | — |
| C5 | BART는 질문과 검색한 구절을 이어 붙인 입력을 받는다. | 이 논문의 BART-large 생성기 | pdf p.3 §2.3 | — |
| C6 | 생성하는 작품명에 따라 높은 사후확률을 갖는 문서가 달라진다. | RAG-Token의 헤밍웨이 관련 Jeopardy 질문 생성 사례 | pdf p.7 Figure 2 | — |
| C7 | 저자들은 세 과제에서 당시 최고 성능을 보고한다. | 초록의 개방형 질문 응답 결과 요약 | pdf p.1 Abstract | — |
| C8 | 저자들은 Natural Questions, WebQuestions, CuratedTrec에서 당시 최고 성능을 보고한다. | 서론의 결과 요약에서 TriviaQA는 별도로 설명 | pdf p.2 open Natural Questions | — |
| C9 | 저자들은 네 과제에서 당시 최고 성능을 보고하되 TriviaQA에는 조건을 붙인다. | TriviaQA는 T5와 비교하는 시험셋에 한정 | pdf p.5 §4.1 | — |
| C10 | 질문 응답은 정답 일치율로 평가하고 T5와 비교하기 위해 TQA-Wiki도 사용한다. | 개방형 질문 응답의 Exact Match 평가 | pdf p.4 §3.1 | — |
| C11 | 표준 평가는 공개 Web 개발셋을 시험용으로 쓰고, 별도 평가는 공식 Wikipedia 시험셋을 쓴다. | TriviaQA의 두 평가 방식 | pdf p.18 Appendix D | — |
| C12 | DPR 57.9가 RAG-Sequence 56.8과 RAG-Token 55.2보다 높다. | 표준 TriviaQA 시험, EM, TQA 왼쪽 열 | pdf p.6 Table 1 | 57.9, 56.8, 55.2 |
| C13 | RAG-Sequence 68.0과 RAG-Token 66.1이 T5-11B+SSM 60.5보다 높다. | TQA-Wiki 시험, EM, TQA 오른쪽 열 | pdf p.6 Table 1 | 68.0, 66.1, 60.5 |

[C1]: https://arxiv.org/pdf/2005.11401v4#page=2
[C2]: https://arxiv.org/pdf/2005.11401v4#page=3
[C3]: https://arxiv.org/pdf/2005.11401v4#page=1
[C4]: https://arxiv.org/pdf/2005.11401v4#page=3
[C5]: https://arxiv.org/pdf/2005.11401v4#page=3
[C6]: https://arxiv.org/pdf/2005.11401v4#page=7
[C7]: https://arxiv.org/pdf/2005.11401v4#page=1
[C8]: https://arxiv.org/pdf/2005.11401v4#page=2
[C9]: https://arxiv.org/pdf/2005.11401v4#page=5
[C10]: https://arxiv.org/pdf/2005.11401v4#page=4
[C11]: https://arxiv.org/pdf/2005.11401v4#page=18
[C12]: https://arxiv.org/pdf/2005.11401v4#page=6
[C13]: https://arxiv.org/pdf/2005.11401v4#page=6
