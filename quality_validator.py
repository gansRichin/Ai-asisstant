# quality_validator.py
from typing import Dict, Optional, List
import re

class RequirementsQualityValidator:
    """Валидация качества бизнес-требований по критериям SMART"""
    
    def __init__(self):
        # Ключевые слова для проверки измеримости
        self.measurable_keywords = [
            "процент", "%", "количество", "число", "время", "минут", "секунд", "часов",
            "дней", "раз", "штук", "единиц", "метрик", "kpi", "показател",
            # Kazakh
            "пайыз", "саны", "мөлшері", "сан", "уақыт", "сағат", "күн", "рет", "дана", 
            "бірлік", "көрсеткіш"
        ]
        
        # Ключевые слова для проверки конкретности
        self.specific_keywords = [
            "автоматизация", "создание", "разработка", "внедрение", "оптимизация",
            "улучшение", "снижение", "повышение", "формирование", "генерация",
            # Kazakh
            "автоматтандыру", "құру", "жасау", "әзірлеу", "енгізу", "оңтайландыру", 
            "жақсарту", "төмендету", "азайту", "арттыру", "көтеру", "қалыптастыру"
        ]
    
    def validate_all(self, slots: Dict[str, Optional[str]]) -> Dict[str, any]:
        """Полная валидация всех требований"""
        results = {
            "overall_score": 0,
            "is_high_quality": False,
            "completeness": self._check_completeness(slots),
            "goal_quality": self._validate_goal(slots.get("goal")),
            "scope_quality": self._validate_scope(slots.get("scope")),
            "rules_quality": self._validate_rules(slots.get("rules")),
            "kpi_quality": self._validate_kpi(slots.get("kpi")),
            "recommendations": []
        }
        
        # Расчет общего балла
        scores = [
            results["completeness"]["score"],
            results["goal_quality"]["score"],
            results["scope_quality"]["score"],
            results["rules_quality"]["score"],
            results["kpi_quality"]["score"]
        ]
        results["overall_score"] = round(sum(scores) / len(scores), 1)
        results["is_high_quality"] = results["overall_score"] >= 70
        
        # Сбор рекомендаций
        for key in ["goal_quality", "scope_quality", "rules_quality", "kpi_quality"]:
            results["recommendations"].extend(results[key].get("recommendations", []))
        
        return results
    
    def _check_completeness(self, slots: Dict[str, Optional[str]]) -> Dict:
        """Проверка полноты заполнения"""
        required_fields = ["goal", "scope", "rules", "kpi", "artifacts"]
        filled = sum(1 for field in required_fields if slots.get(field))
        pct = round((filled / len(required_fields)) * 100, 1)
        
        return {
            "score": pct,
            "filled_fields": filled,
            "total_fields": len(required_fields),
            "missing_fields": [f for f in required_fields if not slots.get(f)]
        }
    
    def _validate_goal(self, goal: Optional[str]) -> Dict:
        """Валидация цели (Specific, Measurable, Achievable)"""
        if not goal:
            return {
                "score": 0,
                "is_specific": False,
                "is_measurable": False,
                "recommendations": ["Цель не указана"]
            }
        
        goal_lower = goal.lower()
        
        # Проверка конкретности (есть ли глаголы действия)
        is_specific = any(kw in goal_lower for kw in self.specific_keywords)
        
        # Проверка измеримости
        is_measurable = any(kw in goal_lower for kw in self.measurable_keywords)
        
        # Проверка длины (не слишком короткая, не слишком длинная)
        length_ok = 20 <= len(goal) <= 200
        
        score = 0
        if is_specific: score += 40
        if is_measurable: score += 40
        if length_ok: score += 20
        
        recommendations = []
        if not is_specific:
            recommendations.append("Цель должна быть конкретной (использовать глаголы действия)")
        if not is_measurable:
            recommendations.append("Цель должна содержать измеримые критерии")
        if not length_ok:
            recommendations.append("Цель слишком короткая или слишком длинная")
        
        return {
            "score": score,
            "is_specific": is_specific,
            "is_measurable": is_measurable,
            "length_ok": length_ok,
            "recommendations": recommendations
        }
    
    def _validate_scope(self, scope: Optional[str]) -> Dict:
        """Валидация границ проекта"""
        if not scope:
            return {
                "score": 0,
                "has_boundaries": False,
                "recommendations": ["Scope не указан"]
            }
        
        scope_lower = scope.lower()
        
        # Проверка наличия границ (ключевые слова)
        boundary_keywords = [
            "система", "модуль", "отдел", "процесс", "функция", "компонент",
            # Kazakh
            "жүйе", "бөлім", "үдеріс", "компонент"
        ]
        has_boundaries = any(kw in scope_lower for kw in boundary_keywords)
        
        # Проверка детальности
        is_detailed = len(scope) >= 30
        
        score = 0
        if has_boundaries: score += 60
        if is_detailed: score += 40
        
        recommendations = []
        if not has_boundaries:
            recommendations.append("Scope должен четко определять границы проекта")
        if not is_detailed:
            recommendations.append("Scope требует больше деталей")
        
        return {
            "score": score,
            "has_boundaries": has_boundaries,
            "is_detailed": is_detailed,
            "recommendations": recommendations
        }
    
    def _validate_rules(self, rules: Optional[str]) -> Dict:
        """Валидация бизнес-правил"""
        if not rules:
            return {
                "score": 50,  # Правила опциональны
                "has_constraints": False,
                "recommendations": ["Рекомендуется указать бизнес-правила или ограничения"]
            }
        
        rules_lower = rules.lower()
        
        # Проверка наличия ограничений/условий
        constraint_keywords = [
            "должен", "должна", "необходимо", "требуется", "запрещено", "только", "если",
            # Kazakh
            "тиіс", "керек", "қажет", "талап", "тыйым", "тек", "егер"
        ]
        has_constraints = any(kw in rules_lower for kw in constraint_keywords)
        
        # Проверка структурированности (списки)
        is_structured = any(marker in rules for marker in ["-", "•", "1.", "2.", "\n"])
        
        score = 50  # Базовый балл за наличие
        if has_constraints: score += 30
        if is_structured: score += 20
        
        recommendations = []
        if not has_constraints:
            recommendations.append("Правила должны содержать четкие ограничения или условия")
        if not is_structured:
            recommendations.append("Рекомендуется структурировать правила списком")
        
        return {
            "score": min(score, 100),
            "has_constraints": has_constraints,
            "is_structured": is_structured,
            "recommendations": recommendations
        }
    
    def _validate_kpi(self, kpi: Optional[str]) -> Dict:
        """Валидация KPI (Measurable, Time-bound)"""
        if not kpi:
            return {
                "score": 0,
                "is_measurable": False,
                "has_targets": False,
                "recommendations": ["KPI не указаны"]
            }
        
        kpi_lower = kpi.lower()
        
        # Проверка измеримости
        is_measurable = any(kw in kpi_lower for kw in self.measurable_keywords)
        
        # Проверка наличия целевых значений (числа)
        has_numbers = bool(re.search(r'\d+', kpi))
        
        # Проверка временных рамок
        time_keywords = [
            "день", "неделя", "месяц", "квартал", "год", "ежедневно", "еженедельно",
            # Kazakh
            "күн", "апта", "ай", "тоқсан", "жыл", "сайын"
        ]
        has_timeframe = any(kw in kpi_lower for kw in time_keywords)
        
        score = 0
        if is_measurable: score += 40
        if has_numbers: score += 40
        if has_timeframe: score += 20
        
        recommendations = []
        if not is_measurable:
            recommendations.append("KPI должны быть измеримыми")
        if not has_numbers:
            recommendations.append("KPI должны содержать конкретные целевые значения")
        if not has_timeframe:
            recommendations.append("Рекомендуется указать временные рамки для KPI")
        
        return {
            "score": score,
            "is_measurable": is_measurable,
            "has_targets": has_numbers,
            "has_timeframe": has_timeframe,
            "recommendations": recommendations
        }
    
    def get_quality_badge(self, overall_score: float) -> str:
        """Получение бейджа качества"""
        if overall_score >= 90:
            return "🏆 Отлично"
        elif overall_score >= 70:
            return "✅ Хорошо"
        elif overall_score >= 50:
            return "⚠️ Удовлетворительно"
        else:
            return "❌ Требует доработки"
