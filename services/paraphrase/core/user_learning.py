"""User Learning Engine for auto-freeze term detection.

Tracks terms that users consistently preserve across paraphrasing sessions
and automatically suggests/applies them for future requests.

Key concept: If a user preserves a term 3+ times, auto-freeze it for future requests.
"""
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime

from core.neo4j_client import neo4j_client
from core.redis_client import redis_client
from utils.logger import get_logger


logger = get_logger(__name__)


@dataclass
class UserTermPreference:
    """A term preference learned from user behavior."""
    term: str
    preserve_count: int
    domain: Optional[str] = None
    last_used: Optional[datetime] = None
    auto_freeze: bool = False


@dataclass
class UserLearningProfile:
    """User's learning profile with preserved terms and preferences."""
    user_id: str
    auto_freeze_terms: list[str] = field(default_factory=list)
    term_preferences: list[UserTermPreference] = field(default_factory=list)
    preferred_mode: Optional[str] = None
    total_paraphrases: int = 0


class UserLearningEngine:
    """Tracks and applies user learning for term preservation."""
    
    AUTO_FREEZE_THRESHOLD = 3
    CACHE_TTL = 3600
    
    def __init__(self):
        self._cache_prefix = "user_learning:"
    
    async def get_user_profile(self, user_id: str) -> UserLearningProfile:
        """
        Get or create a user's learning profile.
        
        Args:
            user_id: User identifier
            
        Returns:
            UserLearningProfile with learned preferences
        """
        cache_key = f"{self._cache_prefix}{user_id}"
        cached = await redis_client.get_json(cache_key)
        
        if cached:
            return UserLearningProfile(
                user_id=user_id,
                auto_freeze_terms=cached.get("auto_freeze_terms", []),
                term_preferences=[
                    UserTermPreference(**tp) 
                    for tp in cached.get("term_preferences", [])
                ],
                preferred_mode=cached.get("preferred_mode"),
                total_paraphrases=cached.get("total_paraphrases", 0),
            )
        
        if neo4j_client.is_connected:
            profile = await self._load_from_neo4j(user_id)
            if profile:
                await self._cache_profile(profile)
                return profile
        
        return UserLearningProfile(user_id=user_id)
    
    async def record_preserved_terms(
        self,
        user_id: str,
        terms: list[str],
        mode: str,
        domain: Optional[str] = None,
    ) -> list[str]:
        """
        Record terms that were preserved in a paraphrase.
        
        Returns list of newly auto-frozen terms (crossed threshold).
        
        Args:
            user_id: User identifier
            terms: List of preserved terms
            mode: Paraphrase mode used
            domain: Optional domain detected
            
        Returns:
            List of terms that just became auto-frozen
        """
        if not terms:
            return []
        
        profile = await self.get_user_profile(user_id)
        newly_frozen = []
        
        term_map = {tp.term.lower(): tp for tp in profile.term_preferences}
        
        for term in terms:
            term_lower = term.lower()
            
            if term_lower in term_map:
                pref = term_map[term_lower]
                pref.preserve_count += 1
                pref.last_used = datetime.now()
                
                if pref.preserve_count >= self.AUTO_FREEZE_THRESHOLD and not pref.auto_freeze:
                    pref.auto_freeze = True
                    newly_frozen.append(term)
                    if term not in profile.auto_freeze_terms:
                        profile.auto_freeze_terms.append(term)
            else:
                new_pref = UserTermPreference(
                    term=term,
                    preserve_count=1,
                    domain=domain,
                    last_used=datetime.now(),
                    auto_freeze=False,
                )
                profile.term_preferences.append(new_pref)
                term_map[term_lower] = new_pref
        
        profile.total_paraphrases += 1
        
        await self._save_profile(profile)
        
        if newly_frozen:
            logger.info(
                "terms_auto_frozen",
                user_id=user_id,
                newly_frozen=newly_frozen,
                total_auto_freeze=len(profile.auto_freeze_terms),
            )
        
        return newly_frozen
    
    async def get_auto_freeze_terms(
        self,
        user_id: str,
        domain: Optional[str] = None,
    ) -> list[str]:
        """
        Get all auto-freeze terms for a user.
        
        Args:
            user_id: User identifier
            domain: Optional domain to filter by
            
        Returns:
            List of auto-frozen terms
        """
        profile = await self.get_user_profile(user_id)
        
        if domain:
            domain_terms = [
                tp.term for tp in profile.term_preferences
                if tp.auto_freeze and tp.domain == domain
            ]
            return list(set(domain_terms + profile.auto_freeze_terms))
        
        return profile.auto_freeze_terms
    
    async def add_manual_freeze_term(
        self,
        user_id: str,
        term: str,
        domain: Optional[str] = None,
    ) -> bool:
        """
        Manually add a term to auto-freeze list.
        
        Args:
            user_id: User identifier
            term: Term to freeze
            domain: Optional domain
            
        Returns:
            True if added successfully
        """
        profile = await self.get_user_profile(user_id)
        
        if term not in profile.auto_freeze_terms:
            profile.auto_freeze_terms.append(term)
            
            term_lower = term.lower()
            existing = next(
                (tp for tp in profile.term_preferences if tp.term.lower() == term_lower),
                None
            )
            
            if existing:
                existing.auto_freeze = True
            else:
                profile.term_preferences.append(UserTermPreference(
                    term=term,
                    preserve_count=self.AUTO_FREEZE_THRESHOLD,
                    domain=domain,
                    last_used=datetime.now(),
                    auto_freeze=True,
                ))
            
            await self._save_profile(profile)
            
            logger.info(
                "term_manually_frozen",
                user_id=user_id,
                term=term,
                domain=domain,
            )
            
            return True
        
        return False
    
    async def remove_freeze_term(
        self,
        user_id: str,
        term: str,
    ) -> bool:
        """
        Remove a term from auto-freeze list.
        
        Args:
            user_id: User identifier
            term: Term to unfreeze
            
        Returns:
            True if removed successfully
        """
        profile = await self.get_user_profile(user_id)
        
        if term in profile.auto_freeze_terms:
            profile.auto_freeze_terms.remove(term)
            
            for tp in profile.term_preferences:
                if tp.term.lower() == term.lower():
                    tp.auto_freeze = False
                    break
            
            await self._save_profile(profile)
            
            logger.info(
                "term_unfrozen",
                user_id=user_id,
                term=term,
            )
            
            return True
        
        return False
    
    async def _load_from_neo4j(self, user_id: str) -> Optional[UserLearningProfile]:
        """Load user profile from Neo4j."""
        if not neo4j_client.is_connected:
            return None
        
        query = """
        MATCH (u:User {id: $userId})
        OPTIONAL MATCH (u)-[:HAS_FREEZE_TERM]->(t:AutoFreezeTerm)
        WITH u, collect(t) as terms
        RETURN u.preferredMode as preferredMode,
               u.totalParaphrases as totalParaphrases,
               [t IN terms | {
                   term: t.term,
                   preserveCount: t.preserveCount,
                   domain: t.domain,
                   autoFreeze: t.autoFreeze
               }] as termPreferences
        """
        
        try:
            async with neo4j_client.session() as session:
                result = await session.run(query, userId=user_id)
                record = await result.single()
                
                if not record:
                    return None
                
                term_prefs = []
                auto_freeze = []
                
                for tp in record.get("termPreferences", []):
                    pref = UserTermPreference(
                        term=tp["term"],
                        preserve_count=tp.get("preserveCount", 0),
                        domain=tp.get("domain"),
                        auto_freeze=tp.get("autoFreeze", False),
                    )
                    term_prefs.append(pref)
                    if pref.auto_freeze:
                        auto_freeze.append(pref.term)
                
                return UserLearningProfile(
                    user_id=user_id,
                    auto_freeze_terms=auto_freeze,
                    term_preferences=term_prefs,
                    preferred_mode=record.get("preferredMode"),
                    total_paraphrases=record.get("totalParaphrases", 0),
                )
        
        except Exception as e:
            logger.error("neo4j_load_profile_failed", user_id=user_id, error=str(e))
            return None
    
    async def _save_profile(self, profile: UserLearningProfile) -> None:
        """Save profile to cache and Neo4j."""
        await self._cache_profile(profile)
        
        if neo4j_client.is_connected:
            await self._save_to_neo4j(profile)
    
    async def _cache_profile(self, profile: UserLearningProfile) -> None:
        """Cache profile in Redis."""
        cache_key = f"{self._cache_prefix}{profile.user_id}"
        
        data = {
            "auto_freeze_terms": profile.auto_freeze_terms,
            "term_preferences": [
                {
                    "term": tp.term,
                    "preserve_count": tp.preserve_count,
                    "domain": tp.domain,
                    "auto_freeze": tp.auto_freeze,
                }
                for tp in profile.term_preferences
            ],
            "preferred_mode": profile.preferred_mode,
            "total_paraphrases": profile.total_paraphrases,
        }
        
        await redis_client.set_json(cache_key, data, ttl=self.CACHE_TTL)
    
    async def _save_to_neo4j(self, profile: UserLearningProfile) -> None:
        """Save profile to Neo4j."""
        if not neo4j_client.is_connected:
            return
        
        query = """
        MERGE (u:User {id: $userId})
        SET u.preferredMode = $preferredMode,
            u.totalParaphrases = $totalParaphrases,
            u.updatedAt = datetime()
        
        WITH u
        UNWIND $terms AS term
        MERGE (t:AutoFreezeTerm {userId: $userId, term: term.term})
        SET t.preserveCount = term.preserveCount,
            t.domain = term.domain,
            t.autoFreeze = term.autoFreeze,
            t.updatedAt = datetime()
        MERGE (u)-[:HAS_FREEZE_TERM]->(t)
        """
        
        try:
            async with neo4j_client.session() as session:
                await session.run(
                    query,
                    userId=profile.user_id,
                    preferredMode=profile.preferred_mode,
                    totalParaphrases=profile.total_paraphrases,
                    terms=[
                        {
                            "term": tp.term,
                            "preserveCount": tp.preserve_count,
                            "domain": tp.domain,
                            "autoFreeze": tp.auto_freeze,
                        }
                        for tp in profile.term_preferences
                        if tp.preserve_count >= 2
                    ],
                )
        except Exception as e:
            logger.error("neo4j_save_profile_failed", 
                        user_id=profile.user_id, error=str(e))


user_learning = UserLearningEngine()
