// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/016.rs  SHA256: d0ea4403a19a6d713e1d7197d0a9c2536e3e2a0fe56b269b3c4c629f445fff50
#[macro_export]
macro_rules! impl_serializable {
    ($thing:ident, $($field:ident),+) => {
        impl Serializable for $thing {
            fn serialize(&self) -> Vec<u8> {
                let mut ret = Vec::new();
                $( ret.extend(self.$field.serialize().into_iter()); )+
                ret
            }

            fn serialize_iter<'a>(&'a self) -> SerializeIter<'a> {
                SerializeIter {
                    data_iter: None,
                    sub_iter_iter: Box::new(vec![
                        $( &self.$field as &dyn Serializable, )+
                    ].into_iter()),
                    sub_iter: None,
                    sub_started: false,
                }
            }

            fn deserialize<I: Iterator<Item = u8>>(mut iter: I) -> Result<$thing> {
                use crate::util::misc::prepend_err;
                Ok($thing {
                    $( $field: prepend_err(stringify!($field), Serializable::deserialize(iter.by_ref()))?, )+
                })
            }
        }
    };
}

#[macro_export]
macro_rules! impl_serializable_newtype {
    ($thing:ident, $parent:ty) => {
        impl Serializable for $thing {
            fn serialize(&self) -> Vec<u8> {
                let &$thing(ref data) = self;
                data.serialize()
            }

            fn deserialize<I: Iterator<Item = u8>>(iter: I) -> ::std::io::Result<$thing> {
                let raw = Serializable::deserialize(iter);
                raw.map(|ok| $thing(ok))
            }
        }
    };
}

#[macro_export]
macro_rules! impl_message {
    ($thing:ident, $name:expr) => {
        impl $thing {
            /// Returns a human-readable description of the message.
            fn command() -> String {
                $name.to_string()
            }
        }

        impl Message for $thing {
            fn command(&self) -> String {
                $thing::command()
            }
        }
    };
}
