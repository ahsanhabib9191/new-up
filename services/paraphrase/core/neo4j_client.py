"""Neo4j client for paraphrase service with vector search capabilities."""
import asyncio
from typing import Any, Optional
from contextlib import asynccontextmanager

from neo4j import AsyncGraphDatabase, AsyncDriver
from neo4j.exceptions import ServiceUnavailable, AuthError

from core.config import get_settings
from utils.logger import get_logger


logger = get_logger(__name__)
settings = get_settings()


class Neo4jClient:
    """Async Neo4j client with vector search support for paraphrase service."""
    
    def __init__(self):
        self._driver: Optional[AsyncDriver] = None
        self._connected: bool = False
    
    async def connect(self) -> None:
        """Establish connection to Neo4j database."""
        if not settings.neo4j_uri or not settings.neo4j_password:
            logger.warning("neo4j_not_configured", 
                          reason="Missing NEO4J_URI or NEO4J_PASSWORD")
            return
        
        try:
            self._driver = AsyncGraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
                max_connection_lifetime=3600,
                max_connection_pool_size=50,
                connection_acquisition_timeout=30,
            )
            await self._driver.verify_connectivity()
            self._connected = True
            logger.info("neo4j_connected", uri=settings.neo4j_uri[:30] + "...")
        except AuthError as e:
            logger.error("neo4j_auth_failed", error=str(e))
            self._connected = False
        except ServiceUnavailable as e:
            logger.error("neo4j_unavailable", error=str(e))
            self._connected = False
        except Exception as e:
            logger.error("neo4j_connection_failed", error=str(e))
            self._connected = False
    
    async def disconnect(self) -> None:
        """Close Neo4j connection."""
        if self._driver:
            await self._driver.close()
            self._driver = None
            self._connected = False
            logger.info("neo4j_disconnected")
    
    @property
    def is_connected(self) -> bool:
        """Check if connected to Neo4j."""
        return self._connected and self._driver is not None
    
    async def health_check(self) -> dict[str, Any]:
        """Check Neo4j connection health."""
        if not self.is_connected or not self._driver:
            return {
                "healthy": False,
                "reason": "not_connected",
                "configured": bool(settings.neo4j_uri),
            }
        
        try:
            async with self._driver.session() as session:
                result = await session.run("RETURN 1 as health")
                await result.consume()
            return {"healthy": True}
        except Exception as e:
            return {"healthy": False, "reason": str(e)}
    
    @asynccontextmanager
    async def session(self, database: str = "neo4j"):
        """Get a Neo4j session context manager."""
        if not self._driver:
            raise RuntimeError("Neo4j not connected")
        
        session = self._driver.session(database=database)
        try:
            yield session
        finally:
            await session.close()
    
    async def vector_search(
        self,
        query_embedding: list[float],
        index_name: str = "sentence_embedding_index",
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """
        Search for similar sentences using vector index.
        
        Args:
            query_embedding: The embedding vector to search with
            index_name: Name of the vector index
            top_k: Number of results to return
            
        Returns:
            List of matching nodes with scores
        """
        if not self.is_connected:
            logger.warning("neo4j_vector_search_skipped", reason="not_connected")
            return []
        
        query = """
        WITH $queryEmbedding AS embedding
        CALL db.index.vector.queryNodes($indexName, $topK, embedding)
        YIELD node, score
        RETURN node.id AS id, node.text AS text, score
        ORDER BY score DESC
        """
        
        try:
            async with self.session() as session:
                result = await session.run(
                    query,
                    queryEmbedding=query_embedding,
                    indexName=index_name,
                    topK=top_k,
                )
                records = await result.data()
                logger.info("neo4j_vector_search_completed", 
                           results=len(records), 
                           top_k=top_k)
                return records
        except Exception as e:
            logger.error("neo4j_vector_search_failed", error=str(e))
            return []
    
    async def upsert_sentence(
        self,
        sentence_id: str,
        text: str,
        embedding: list[float],
    ) -> bool:
        """
        Insert or update a sentence with its embedding.
        
        Args:
            sentence_id: Unique identifier for the sentence
            text: The sentence text
            embedding: The embedding vector
            
        Returns:
            True if successful
        """
        if not self.is_connected:
            return False
        
        query = """
        MERGE (s:Sentence {id: $id})
        SET s.text = $text,
            s.embedding = $embedding,
            s.updatedAt = datetime()
        ON CREATE SET s.createdAt = datetime()
        RETURN s.id AS id
        """
        
        try:
            async with self.session() as session:
                result = await session.run(
                    query,
                    id=sentence_id,
                    text=text,
                    embedding=embedding,
                )
                record = await result.single()
                return record is not None
        except Exception as e:
            logger.error("neo4j_upsert_failed", 
                        sentence_id=sentence_id, 
                        error=str(e))
            return False
    
    async def batch_upsert_sentences(
        self,
        sentences: list[dict[str, Any]],
    ) -> int:
        """
        Batch insert/update sentences with embeddings.
        
        Args:
            sentences: List of dicts with 'id', 'text', 'embedding' keys
            
        Returns:
            Number of sentences upserted
        """
        if not self.is_connected:
            return 0
        
        query = """
        UNWIND $sentences AS sent
        MERGE (s:Sentence {id: sent.id})
        SET s.text = sent.text, 
            s.embedding = sent.embedding,
            s.updatedAt = datetime()
        ON CREATE SET s.createdAt = datetime()
        RETURN count(s) AS count
        """
        
        try:
            async with self.session() as session:
                result = await session.run(query, sentences=sentences)
                record = await result.single()
                count = record["count"] if record else 0
                logger.info("neo4j_batch_upsert_completed", count=count)
                return count
        except Exception as e:
            logger.error("neo4j_batch_upsert_failed", error=str(e))
            return 0
    
    async def get_paraphrase_candidates(
        self,
        query_embedding: list[float],
        threshold: float = 0.8,
        top_k: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Get paraphrase candidates based on semantic similarity.
        
        Args:
            query_embedding: Embedding of the input text
            threshold: Minimum similarity score (0-1)
            top_k: Maximum candidates to return
            
        Returns:
            List of similar sentences above threshold
        """
        results = await self.vector_search(query_embedding, top_k=top_k)
        return [r for r in results if r.get("score", 0) >= threshold]
    
    async def save_paraphrase_history(
        self,
        user_id: str,
        input_text: str,
        output_text: str,
        mode: str,
        input_embedding: Optional[list[float]] = None,
    ) -> bool:
        """
        Save paraphrase history to Neo4j.
        
        Args:
            user_id: User identifier
            input_text: Original text
            output_text: Paraphrased text
            mode: Paraphrase mode used
            input_embedding: Optional embedding for the input (for future semantic linking)
            
        Returns:
            True if successful
        """
        if not self.is_connected:
            return False
        
        query = """
        MERGE (u:User {id: $userId})
        CREATE (h:ParaphraseHistory {
            id: randomUUID(),
            inputText: $inputText,
            outputText: $outputText,
            mode: $mode,
            createdAt: datetime()
        })
        CREATE (u)-[:HAS_HISTORY]->(h)
        RETURN h.id AS historyId
        """
        
        try:
            async with self.session() as session:
                result = await session.run(
                    query,
                    userId=user_id,
                    inputText=input_text,
                    outputText=output_text,
                    mode=mode,
                )
                record = await result.single()
                logger.info("neo4j_history_saved", 
                           user_id=user_id, 
                           mode=mode,
                           has_embedding=input_embedding is not None)
                return record is not None
        except Exception as e:
            logger.error("neo4j_save_history_failed", error=str(e))
            return False
    
    async def get_user_history(
        self,
        user_id: str,
        limit: int = 20,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        """
        Get paraphrase history for a user.
        
        Args:
            user_id: User identifier
            limit: Max results to return
            skip: Results to skip for pagination
            
        Returns:
            List of history records
        """
        if not self.is_connected:
            return []
        
        query = """
        MATCH (u:User {id: $userId})-[:HAS_HISTORY]->(h:ParaphraseHistory)
        RETURN h.id AS id,
               h.inputText AS inputText,
               h.outputText AS outputText,
               h.mode AS mode,
               h.createdAt AS createdAt
        ORDER BY h.createdAt DESC
        SKIP $skip
        LIMIT $limit
        """
        
        try:
            async with self.session() as session:
                result = await session.run(
                    query,
                    userId=user_id,
                    limit=limit,
                    skip=skip,
                )
                return await result.data()
        except Exception as e:
            logger.error("neo4j_get_history_failed", error=str(e))
            return []


neo4j_client = Neo4jClient()
