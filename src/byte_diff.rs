// Compare streams in bounded memory. Different read block sizes do not affect alignment.
use std::io::{self, BufRead};

pub fn compare(mut left: impl BufRead, mut right: impl BufRead) -> io::Result<(u64, Option<u64>)> {
    let (mut offset, mut changed, mut first) = (0u64, 0u64, None);
    loop {
        let a = left.fill_buf()?;
        let b = right.fill_buf()?;
        if a.is_empty() && b.is_empty() { break; }
        let shared = a.len().min(b.len());
        let n = if shared == 0 { a.len().max(b.len()) } else { shared };
        if shared == 0 {
            first.get_or_insert(offset);
            changed += n as u64;
        } else {
            for i in 0..n {
                if a[i] != b[i] {
                    first.get_or_insert(offset + i as u64);
                    changed += 1;
                }
            }
        }
        let (na, nb) = (a.len().min(n), b.len().min(n));
        left.consume(na);
        right.consume(nb);
        offset += n as u64;
    }
    Ok((changed, first))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::BufReader;
    #[test]
    fn unequal_buffers_and_trailing_bytes() {
        for n in 1..6 {
            let run = |a, b| compare(BufReader::with_capacity(n, a), BufReader::with_capacity(3, b)).unwrap();
            assert_eq!(run(&b"abcdef"[..], &b"abXde"[..]), (2, Some(2)));
            assert_eq!(run(&b""[..], &b"xyz"[..]), (3, Some(0)));
            assert_eq!(run(&b"same"[..], &b"same"[..]), (0, None));
        }
    }
}
