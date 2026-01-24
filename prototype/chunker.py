"""
Text Chunker Module
Splits text into overlapping chunks suitable for embedding.

Uses token-based chunking (512 tokens, 64 overlap) with paragraph awareness.
"""

import re
from dataclasses import dataclass
from typing import Iterator

import tiktoken
from rich.console import Console

console = Console()


@dataclass
class Chunk:
    """A text chunk ready for embedding."""
    text: str
    token_count: int
    chunk_index: int
    # Source attribution
    source_title: str
    source_path: str
    source_zim: str
    # Position in original
    start_char: int
    end_char: int


class TextChunker:
    """
    Token-based text chunker with overlap.
    
    Uses tiktoken (cl100k_base) for accurate token counting.
    Respects paragraph boundaries when possible.
    """
    
    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 64,
        min_chunk_size: int = 100,
    ):
        """
        Initialize the chunker.
        
        Args:
            chunk_size: Target tokens per chunk
            chunk_overlap: Overlap tokens between chunks
            min_chunk_size: Minimum tokens to keep a chunk
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size
        
        # Use cl100k_base (GPT-4 tokenizer) - reasonable proxy for most models
        self.tokenizer = tiktoken.get_encoding("cl100k_base")
        
    def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        return len(self.tokenizer.encode(text))
    
    def _split_into_paragraphs(self, text: str) -> list[str]:
        """Split text into paragraphs."""
        # Split on double newlines or more
        paragraphs = re.split(r'\n\s*\n', text)
        # Filter empty paragraphs
        return [p.strip() for p in paragraphs if p.strip()]
    
    def _split_into_sentences(self, text: str) -> list[str]:
        """Split text into sentences (rough approximation)."""
        # Simple sentence splitting - handles most cases
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _force_split_by_tokens(self, text: str) -> list[str]:
        """Force split text into chunks of max chunk_size tokens.
        
        Used as a fallback when text cannot be split by sentences.
        Tries to split on newlines or spaces when possible.
        """
        tokens = self.tokenizer.encode(text)
        if len(tokens) <= self.chunk_size:
            return [text]
        
        chunks = []
        # Split by lines first for better boundaries (e.g., tables)
        lines = text.split('\n')
        current_chunk_lines = []
        current_tokens = 0
        
        for line in lines:
            line_tokens = self.count_tokens(line)
            
            # If a single line exceeds chunk_size, split it by tokens
            if line_tokens > self.chunk_size:
                # Flush current chunk
                if current_chunk_lines:
                    chunks.append('\n'.join(current_chunk_lines))
                    current_chunk_lines = []
                    current_tokens = 0
                
                # Split this line by tokens
                line_tokens_list = self.tokenizer.encode(line)
                for i in range(0, len(line_tokens_list), self.chunk_size - self.chunk_overlap):
                    chunk_tokens = line_tokens_list[i:i + self.chunk_size]
                    chunk_text = self.tokenizer.decode(chunk_tokens)
                    if chunk_text.strip():
                        chunks.append(chunk_text)
            elif current_tokens + line_tokens > self.chunk_size:
                # Yield current chunk and start new one
                if current_chunk_lines:
                    chunks.append('\n'.join(current_chunk_lines))
                current_chunk_lines = [line]
                current_tokens = line_tokens
            else:
                current_chunk_lines.append(line)
                current_tokens += line_tokens
        
        # Don't forget the last chunk
        if current_chunk_lines:
            chunks.append('\n'.join(current_chunk_lines))
        
        return [c for c in chunks if c.strip()]

    def chunk_text(
        self,
        text: str,
        source_title: str = "",
        source_path: str = "",
        source_zim: str = "",
    ) -> Iterator[Chunk]:
        """
        Split text into overlapping chunks.
        
        Tries to respect paragraph/sentence boundaries while staying close
        to target chunk size.
        
        Args:
            text: The text to chunk
            source_title: Title for attribution
            source_path: Path for attribution
            source_zim: Source ZIM name
            
        Yields:
            Chunk objects
        """
        if not text.strip():
            return
        
        # Split into paragraphs first
        paragraphs = self._split_into_paragraphs(text)
        
        current_chunk_parts: list[str] = []
        current_tokens = 0
        chunk_index = 0
        char_position = 0
        chunk_start_char = 0
        
        for para in paragraphs:
            para_tokens = self.count_tokens(para)
            
            # If paragraph alone exceeds chunk size, split it further
            if para_tokens > self.chunk_size:
                # Flush current chunk if any
                if current_chunk_parts:
                    chunk_text = "\n\n".join(current_chunk_parts)
                    if self.count_tokens(chunk_text) >= self.min_chunk_size:
                        yield Chunk(
                            text=chunk_text,
                            token_count=self.count_tokens(chunk_text),
                            chunk_index=chunk_index,
                            source_title=source_title,
                            source_path=source_path,
                            source_zim=source_zim,
                            start_char=chunk_start_char,
                            end_char=char_position,
                        )
                        chunk_index += 1
                    current_chunk_parts = []
                    current_tokens = 0
                    chunk_start_char = char_position
                
                # Try to split paragraph into sentences first
                sentences = self._split_into_sentences(para)
                
                # If no good sentence split or sentences are still too long,
                # fall back to force splitting by tokens
                max_sent_tokens = max(self.count_tokens(s) for s in sentences) if sentences else para_tokens
                if not sentences or max_sent_tokens > self.chunk_size:
                    # Force split the entire paragraph by tokens
                    force_chunks = self._force_split_by_tokens(para)
                    for fc in force_chunks:
                        fc_tokens = self.count_tokens(fc)
                        if fc_tokens >= self.min_chunk_size:
                            yield Chunk(
                                text=fc,
                                token_count=fc_tokens,
                                chunk_index=chunk_index,
                                source_title=source_title,
                                source_path=source_path,
                                source_zim=source_zim,
                                start_char=char_position,
                                end_char=char_position + len(fc),
                            )
                            chunk_index += 1
                        char_position += len(fc)
                    char_position += 2  # paragraph break
                    continue
                
                # Process sentences normally
                for sentence in sentences:
                    sent_tokens = self.count_tokens(sentence)
                    
                    if current_tokens + sent_tokens > self.chunk_size and current_chunk_parts:
                        # Yield current chunk
                        chunk_text = " ".join(current_chunk_parts)
                        if self.count_tokens(chunk_text) >= self.min_chunk_size:
                            yield Chunk(
                                text=chunk_text,
                                token_count=self.count_tokens(chunk_text),
                                chunk_index=chunk_index,
                                source_title=source_title,
                                source_path=source_path,
                                source_zim=source_zim,
                                start_char=chunk_start_char,
                                end_char=char_position,
                            )
                            chunk_index += 1
                        
                        # Keep overlap
                        overlap_parts = []
                        overlap_tokens = 0
                        for part in reversed(current_chunk_parts):
                            part_tokens = self.count_tokens(part)
                            if overlap_tokens + part_tokens <= self.chunk_overlap:
                                overlap_parts.insert(0, part)
                                overlap_tokens += part_tokens
                            else:
                                break
                        
                        current_chunk_parts = overlap_parts
                        current_tokens = overlap_tokens
                        chunk_start_char = char_position - sum(len(p) for p in overlap_parts)
                    
                    current_chunk_parts.append(sentence)
                    current_tokens += sent_tokens
                    char_position += len(sentence) + 1
                    
            # Normal paragraph - add to current chunk
            elif current_tokens + para_tokens > self.chunk_size and current_chunk_parts:
                # Yield current chunk
                chunk_text = "\n\n".join(current_chunk_parts)
                if self.count_tokens(chunk_text) >= self.min_chunk_size:
                    yield Chunk(
                        text=chunk_text,
                        token_count=self.count_tokens(chunk_text),
                        chunk_index=chunk_index,
                        source_title=source_title,
                        source_path=source_path,
                        source_zim=source_zim,
                        start_char=chunk_start_char,
                        end_char=char_position,
                    )
                    chunk_index += 1
                
                # Keep overlap - take last paragraph(s) that fit in overlap
                overlap_parts = []
                overlap_tokens = 0
                for part in reversed(current_chunk_parts):
                    part_tokens = self.count_tokens(part)
                    if overlap_tokens + part_tokens <= self.chunk_overlap:
                        overlap_parts.insert(0, part)
                        overlap_tokens += part_tokens
                    else:
                        break
                
                current_chunk_parts = overlap_parts + [para]
                current_tokens = overlap_tokens + para_tokens
                chunk_start_char = char_position - sum(len(p) for p in overlap_parts)
            else:
                current_chunk_parts.append(para)
                current_tokens += para_tokens
            
            char_position += len(para) + 2  # +2 for paragraph break
        
        # Yield final chunk
        if current_chunk_parts:
            chunk_text = "\n\n".join(current_chunk_parts)
            if self.count_tokens(chunk_text) >= self.min_chunk_size:
                yield Chunk(
                    text=chunk_text,
                    token_count=self.count_tokens(chunk_text),
                    chunk_index=chunk_index,
                    source_title=source_title,
                    source_path=source_path,
                    source_zim=source_zim,
                    start_char=chunk_start_char,
                    end_char=char_position,
                )


def main():
    """Test the chunker."""
    # Sample text for testing
    sample_text = """
    Amoxicillin is a penicillin-type antibiotic used to treat a wide variety of bacterial infections. 
    It works by stopping the growth of bacteria. This antibiotic treats only bacterial infections. 
    It will not work for viral infections (such as common cold, flu).

    Using any antibiotic when it is not needed can cause it to not work for future infections.
    Amoxicillin is also used with other medications to treat stomach/intestinal ulcers caused by 
    the bacteria H. pylori and to prevent the ulcers from returning.

    How to use Amoxicillin:
    
    Take this medication by mouth with or without food as directed by your doctor, usually every 
    8 or 12 hours. The dosage is based on your medical condition and response to treatment.
    
    For the best effect, take this antibiotic at evenly spaced times. To help you remember, take 
    this medication at the same time(s) every day.
    
    Continue to take this medication until the full prescribed amount is finished, even if symptoms 
    disappear after a few days. Stopping the medication too early may result in a return of the infection.

    Side Effects:
    
    Nausea, vomiting, or diarrhea may occur. If any of these effects persist or worsen, tell your 
    doctor or pharmacist promptly.
    
    Remember that this medication has been prescribed because your doctor has judged that the 
    benefit to you is greater than the risk of side effects. Many people using this medication 
    do not have serious side effects.
    
    Tell your doctor right away if you have any serious side effects, including: persistent nausea/vomiting, 
    severe stomach/abdominal pain, yellowing eyes/skin, dark urine, unusual fatigue, new signs of infection 
    (such as fever, persistent sore throat), easy bruising/bleeding.
    """
    
    chunker = TextChunker(chunk_size=150, chunk_overlap=30, min_chunk_size=50)
    
    console.print("[bold]Text Chunker Test[/bold]\n")
    console.print(f"Settings: chunk_size={chunker.chunk_size}, overlap={chunker.chunk_overlap}, min={chunker.min_chunk_size}\n")
    
    chunks = list(chunker.chunk_text(
        sample_text,
        source_title="Amoxicillin",
        source_path="A/Amoxicillin",
        source_zim="wikipedia_medicine",
    ))
    
    console.print(f"[green]Generated {len(chunks)} chunks[/green]\n")
    
    for chunk in chunks:
        console.print(f"[bold]Chunk {chunk.chunk_index}[/bold] ({chunk.token_count} tokens)")
        console.print(f"[dim]{chunk.text[:150]}...[/dim]\n")


if __name__ == "__main__":
    main()
