import math
##########################################
# ベクトル演算を行うユーティリティクラス
##########################################
class VectorMath:
    ##########################################
    # ベクトルのノルムを計算する（ 各要素を2乗して足し、平方根をとる ）
    ##########################################
    @staticmethod
    def calc_norm(vec: list[float]) -> float:
        return math.sqrt(sum(x * x for x in vec))
    ##########################################
    # コサイン類似度を計算する
    ##########################################
    @staticmethod
    def _calc_cosine(
        vec_a: list[float],
        vec_b: list[float],
        norm_a: float,
        norm_b: float,
    ) -> float:
        # ゼロの除算防止
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        # 2つのベクトルの内積を計算する（要素ごとの積の合計）
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        # 内積を2つのノルムの積で割ってコサイン類似度を返す
        return dot / (norm_a * norm_b)
    ##########################################
    # 2つのベクトルの近さを測る
    ##########################################
    @staticmethod
    def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
        # ベクトルのノルムを計算する
        norm_a = VectorMath.calc_norm(vec_a)
        norm_b = VectorMath.calc_norm(vec_b)
        # コサイン類似度を計算する
        return VectorMath._calc_cosine(vec_a, vec_b, norm_a, norm_b)
    ####################################################
    # 【norm_bが事前計算済み】2つのベクトルの近さを測る
    ####################################################
    @staticmethod
    def cosine_similarity_with_norm(
        vec_a: list[float],
        vec_b: list[float],
        norm_b: float,
    ) -> float:
        # ベクトルのノルムを計算する
        norm_a = VectorMath.calc_norm(vec_a)
        # コサイン類似度を計算する
        return VectorMath._calc_cosine(vec_a, vec_b, norm_a, norm_b)
        