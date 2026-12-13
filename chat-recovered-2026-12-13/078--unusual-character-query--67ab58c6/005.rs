// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/005.rs  SHA256: 9d2a8697c6279b6846048e78169cb82010aa0e5081c428f9a51dc463c54c5d8a
// Rust Bitcoin Library
// Written in 2014 by
//   Andrew Poelstra <apoelstra@wpsoftware.net>
//
// To the extent possible under law, the author(s) have dedicated all
// copyright and related and neighboring rights to this software to
// the public domain worldwide. This software is distributed without
// any warranty.
//
// You should have received a copy of the CC0 Public Domain Dedication
// along with this software.
// If not, see <http://creativecommons.org/publicdomain/zero/1.0/>.

#![doc(
    html_logo_url = "https://www.wpsoftware.net/rustdoc/logo.png",
    html_favicon_url = "https://www.wpsoftware.net/rustdoc/favicon.ico"
)]
//! # Abstract Bitcoin Listener
//!
//! This module defines a listener on the Bitcoin network which is able
//! to connect to a peer, send network messages, and receive Bitcoin data.

use std::io::{Error, ErrorKind, Result};
use std::thread;
use std::sync::mpsc::{Receiver, channel};
use std::time::Duration;

use blockdata::block::{Block, BlockHeader};
use network::serialize::{Serializable, Message};
use network::message_network::{VersionAckMessage, PingMessage, PongMessage};
use network::message_blockdata::{InventoryMessage, Inventory, HeadersMessage};
use network::socket::Socket;
use network::constants;

/// Container for communication channels with the listening thread.
pub struct ListenerChannels {
    /// Receiver for new blocks received from the peer.
    pub block_rx: Receiver<Box<Block>>,
    /// Receiver for new block headers received from the peer.
    pub header_rx: Receiver<Option<Box<BlockHeader>>>,
    /// Receiver for new inventory messages received from the peer.
    pub inv_rx: Receiver<Vec<Inventory>>,
}

/// A listener that can connect to a peer, send messages, and receive Bitcoin network data.
pub trait Listener {
    /// Returns the peer’s network address as a string.
    fn peer(&self) -> &str;
    /// Returns the port on which we have connected to the peer.
    fn port(&self) -> u16;

    /// Main listen loop.
    ///
    /// This method opens a socket, sends the version message, and spawns a
    /// thread to continuously process incoming messages.
    fn start(&self) -> Result<(ListenerChannels, Socket)> {
        // Open and connect the socket.
        let mut ret_sock = Socket::new(constants::MAGIC_BITCOIN);
        ret_sock.connect(self.peer(), self.port())?;

        let mut sock = ret_sock.clone();

        let (block_tx, block_rx) = channel();
        let (header_tx, header_rx) = channel();
        let (inv_tx, inv_rx) = channel();

        // Send the version message to the peer.
        let version_message = sock.version_message(0)?;
        sock.send_message(&version_message)?;

        // Spawn the message loop in a separate thread.
        thread::spawn(move || {
            let mut handshake_complete = false;
            loop {
                // Attempt to receive a new message.
                match sock.receive_message() {
                    Ok(msg) => {
                        // Assume msg.command is a String or can be converted to &str.
                        match msg.command.as_str() {
                            "verack" => {
                                if handshake_complete {
                                    println!("Received second verack (peer is misbehaving)");
                                } else {
                                    handshake_complete = true;
                                }
                            }
                            "version" => {
                                // Respond to a version message with a verack.
                                if let Err(e) = sock.send_message(&VersionAckMessage::new()) {
                                    println!("Warning: error sending verack: {}", e);
                                }
                            }
                            "inv" => {
                                // Deserialize the inventory message.
                                let msg_decode: Result<InventoryMessage> =
                                    Serializable::deserialize(msg.data.into_iter());
                                match msg_decode {
                                    Ok(inv_msg) => {
                                        let InventoryMessage(data) = inv_msg;
                                        // Forward the inventory data.
                                        if let Err(e) = inv_tx.send(data) {
                                            println!("Warning: error sending inventory data: {}", e);
                                        }
                                    }
                                    Err(e) => {
                                        println!("Warning: error decoding inv: {}", e);
                                    }
                                }
                            }
                            "block" => {
                                // Deserialize a block.
                                let block_decode: Result<Block> =
                                    Serializable::deserialize(msg.data.into_iter());
                                match block_decode {
                                    Ok(block) => {
                                        if let Err(e) = block_tx.send(Box::new(block)) {
                                            println!("Warning: error sending block: {}", e);
                                        }
                                    }
                                    Err(e) => {
                                        println!("Warning: error decoding block: {}", e);
                                    }
                                }
                            }
                            "headers" => {
                                // Deserialize a headers message.
                                let msg_decode: Result<HeadersMessage> =
                                    Serializable::deserialize(msg.data.into_iter());
                                match msg_decode {
                                    Ok(headers_msg) => {
                                        let HeadersMessage(mut headers) = headers_msg;
                                        // Iterate over headers (using into_iter)
                                        for header in headers.into_iter() {
                                            if let Err(e) = header_tx.send(Some(Box::new(header.header))) {
                                                println!("Warning: error sending header: {}", e);
                                            }
                                        }
                                        // Signal end-of-headers.
                                        if let Err(e) = header_tx.send(None) {
                                            println!("Warning: error sending header termination: {}", e);
                                        }
                                    }
                                    Err(e) => {
                                        println!("Warning: error decoding headers: {}", e);
                                    }
                                }
                            }
                            "ping" => {
                                // Deserialize a ping message.
                                let msg_decode: Result<PingMessage> =
                                    Serializable::deserialize(msg.data.into_iter());
                                match msg_decode {
                                    Ok(ping) => {
                                        let PingMessage { nonce } = ping;
                                        if let Err(e) = sock.send_message(&PongMessage { nonce }) {
                                            println!("Warning: error sending pong: {}", e);
                                        }
                                    }
                                    Err(e) => {
                                        println!("Warning: error decoding ping: {}", e);
                                    }
                                }
                            }
                            unknown => {
                                println!("Received unknown message type {}", unknown);
                            }
                        }
                    }
                    Err(e) => {
                        println!("Error receiving message: {}", e);
                        thread::sleep(Duration::from_millis(1000));
                    }
                }
            }
        });
        Ok((
            ListenerChannels {
                block_rx,
                header_rx,
                inv_rx,
            },
            ret_sock,
        ))
    }
}
