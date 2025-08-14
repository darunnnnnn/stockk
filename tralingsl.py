import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import matplotlib.pyplot as plt



class EnhancedMomentumStrategy:
    def __init__(self, symbol, initial_capital=100000, leverage=5, stop_loss_pct=0.35, take_profit_pct=0.5):
        """
        Enhanced momentum strategy with custom percentage-based risk management
        
        Parameters:
        - initial_capital: Starting capital (default 1 lakh = 100,000)
        - leverage: Leverage multiplier (default 5x)
        - stop_loss_pct: Stop loss percentage (default 0.35%) 
        - take_profit_pct: Take profit percentage (default 0.5%)
        """
        self.symbol = symbol
        self.initial_capital = initial_capital
        self.leverage = leverage
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.results = []
        self.current_capital = initial_capital
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_pnl = 0
        
        # Calculate risk-reward ratio
        risk_reward_ratio = self.take_profit_pct / self.stop_loss_pct
        
        print(f"=== ENHANCED MOMENTUM STRATEGY SETUP ===")
        print(f"Symbol: {symbol}")
        print(f"Initial Capital: ₹{initial_capital:,}")
        print(f"Leverage: {leverage}x")
        print(f"Effective Buying Power: ₹{initial_capital * leverage:,}")
        print(f"🔴 Stop Loss (SL): {stop_loss_pct}%")
        print(f"🟢 Take Profit (TP): {take_profit_pct}%") 
        print(f"📊 Risk:Reward Ratio: 1:{risk_reward_ratio:.2f}")
        print("✨ Enhanced with Breakeven + Trailing Stops")
        print("=" * 50)
        
    def get_intraday_data(self, date):
        """Get 5-minute interval data for a specific date"""
        try:
            ticker = yf.Ticker(self.symbol)
            start_date = date
            end_date = date + timedelta(days=1)
            
            data = ticker.history(start=start_date, end=end_date, interval="5m")
            return data
        except Exception as e:
            print(f"Error fetching data for {date}: {e}")
            return None
    
    def check_momentum_criteria(self, data, signal_start="11:50", signal_end="12:10"):
        """Check if the day meets the minimum momentum criteria (>0.15%)"""
        if data is None or data.empty:
            return False
            
        data.index = pd.to_datetime(data.index)
        signal_data = data.between_time(signal_start, signal_end)
        
        if signal_data.empty:
            return False
            
        open_price = signal_data['Open'].iloc[0]
        close_price = signal_data['Close'].iloc[-1]
        price_change_pct = ((close_price - open_price) / open_price) * 100
        
        return abs(price_change_pct) >= 0.15
    
    def analyze_signal_window(self, data, signal_start="11:50", signal_end="12:10"):
        """Analyze momentum in the 11:50-12:10 window"""
        if data is None or data.empty:
            return None
            
        data.index = pd.to_datetime(data.index)
        signal_data = data.between_time(signal_start, signal_end)
        
        if signal_data.empty:
            return None
            
        open_price = signal_data['Open'].iloc[0]
        close_price = signal_data['Close'].iloc[-1]
        high_price = signal_data['High'].max()
        low_price = signal_data['Low'].min()
        
        price_change = close_price - open_price
        price_change_pct = (price_change / open_price) * 100
        avg_volume = signal_data['Volume'].mean()
        
        signal = {
            'open': open_price,
            'close': close_price,
            'high': high_price,
            'low': low_price,
            'price_change': price_change,
            'price_change_pct': price_change_pct,
            'volume': avg_volume,
            'direction': 'bullish' if price_change > 0 else 'bearish',
            'signal_strength': abs(price_change_pct)
        }
        
        return signal
    
    def calculate_position_size(self, entry_price):
        """Calculate position size based on available capital and leverage"""
        # Use current capital with leverage for position sizing
        effective_capital = self.current_capital * self.leverage
        
        # Calculate number of shares we can buy
        shares = int(effective_capital / entry_price)
        
        # Actual position value
        position_value = shares * entry_price
        
        return shares, position_value
    
    def execute_trade_with_risk_management(self, data, signal, test_start="12:10", test_end="15:30"):
        """
        Enhanced trade execution with trailing stop and breakeven management
        """
        if signal is None:
            return None
            
        # Get data after signal window for trading
        test_data = data.between_time(test_start, test_end)
        
        if test_data.empty:
            return None
            
        entry_price = signal['close']
        direction = signal['direction']
        
        # Calculate position size
        shares, position_value = self.calculate_position_size(entry_price)
        
        if shares == 0:
            return None
        
        # Initial stop loss and take profit
        if direction == 'bullish':
            initial_stop_loss = entry_price * (1 - self.stop_loss_pct / 100)
            take_profit_price = entry_price * (1 + self.take_profit_pct / 100)
            current_stop_loss = initial_stop_loss
        else:  # bearish
            initial_stop_loss = entry_price * (1 + self.stop_loss_pct / 100)
            take_profit_price = entry_price * (1 - self.take_profit_pct / 100)
            current_stop_loss = initial_stop_loss
        
        # Enhanced tracking variables
        max_favorable_price = entry_price
        breakeven_triggered = False
        
        # Track trade progression
        trade_result = {
            'entry_price': entry_price,
            'shares': shares,
            'position_value': position_value,
            'direction': direction,
            'stop_loss_price': initial_stop_loss,
            'take_profit_price': take_profit_price,
            'final_stop_loss': None,
            'stop_loss_pct': self.stop_loss_pct,
            'take_profit_pct': self.take_profit_pct,
            'exit_reason': None,
            'exit_price': None,
            'exit_time': None,
            'pnl': 0,
            'pnl_pct': 0,
            'trade_duration_minutes': 0,
            'max_favorable_move': 0,
            'breakeven_triggered': False
        }
        
        # Simulate trade execution through the day
        for i, (timestamp, row) in enumerate(test_data.iterrows()):
            current_price = row['Close']
            minutes_elapsed = (i + 1) * 5  # 5-minute intervals
            
            if direction == 'bullish':
                # Track maximum favorable movement
                if current_price > max_favorable_price:
                    max_favorable_price = current_price
                
                # BREAKEVEN MANAGEMENT: Move stop to breakeven after 0.25% profit
                favorable_move_pct = ((current_price - entry_price) / entry_price) * 100
                if favorable_move_pct >= 0.25 and not breakeven_triggered:
                    current_stop_loss = entry_price  # Move stop to breakeven
                    breakeven_triggered = True
                    trade_result['breakeven_triggered'] = True
                
                # TRAILING STOP: Trail stop loss by 0.15% after 0.4% profit
                if favorable_move_pct >= 0.40:
                    trail_stop = current_price * (1 - 0.15 / 100)  # Trail by 0.15%
                    if trail_stop > current_stop_loss:
                        current_stop_loss = trail_stop
                
                # Check exit conditions
                if current_price <= current_stop_loss:
                    if breakeven_triggered:
                        trade_result['exit_reason'] = 'TRAILING_STOP'
                    else:
                        trade_result['exit_reason'] = 'STOP_LOSS'
                    trade_result['exit_price'] = current_stop_loss
                    trade_result['exit_time'] = timestamp
                    trade_result['trade_duration_minutes'] = minutes_elapsed
                    break
                elif current_price >= take_profit_price:
                    trade_result['exit_reason'] = 'TAKE_PROFIT'
                    trade_result['exit_price'] = take_profit_price
                    trade_result['exit_time'] = timestamp
                    trade_result['trade_duration_minutes'] = minutes_elapsed
                    break
                    
            else:  # bearish
                # Track maximum favorable movement
                if current_price < max_favorable_price:
                    max_favorable_price = current_price
                    
                favorable_move_pct = ((entry_price - current_price) / entry_price) * 100
                if favorable_move_pct >= 0.25 and not breakeven_triggered:
                    current_stop_loss = entry_price  # Move stop to breakeven
                    breakeven_triggered = True
                    trade_result['breakeven_triggered'] = True
                
                # TRAILING STOP for bearish trades
                if favorable_move_pct >= 0.40:
                    trail_stop = current_price * (1 + 0.15 / 100)  # Trail by 0.15%
                    if trail_stop < current_stop_loss:
                        current_stop_loss = trail_stop
                
                # Check exit conditions
                if current_price >= current_stop_loss:
                    if breakeven_triggered:
                        trade_result['exit_reason'] = 'TRAILING_STOP'
                    else:
                        trade_result['exit_reason'] = 'STOP_LOSS'
                    trade_result['exit_price'] = current_stop_loss
                    trade_result['exit_time'] = timestamp
                    trade_result['trade_duration_minutes'] = minutes_elapsed
                    break
                elif current_price <= take_profit_price:
                    trade_result['exit_reason'] = 'TAKE_PROFIT'
                    trade_result['exit_price'] = take_profit_price
                    trade_result['exit_time'] = timestamp
                    trade_result['trade_duration_minutes'] = minutes_elapsed
                    break
        
        # If no exit condition was met, close at end of day
        if trade_result['exit_reason'] is None:
            trade_result['exit_reason'] = 'END_OF_DAY'
            trade_result['exit_price'] = test_data['Close'].iloc[-1]
            trade_result['exit_time'] = test_data.index[-1]
            trade_result['trade_duration_minutes'] = len(test_data) * 5
        
        # Store final stop loss level
        trade_result['final_stop_loss'] = current_stop_loss
        
        # Calculate maximum favorable movement
        if direction == 'bullish':
            trade_result['max_favorable_move'] = ((max_favorable_price - entry_price) / entry_price) * 100
        else:
            trade_result['max_favorable_move'] = ((entry_price - max_favorable_price) / entry_price) * 100
        
        # Calculate P&L
        if direction == 'bullish':
            pnl_per_share = trade_result['exit_price'] - entry_price
        else:  # bearish (short position)
            pnl_per_share = entry_price - trade_result['exit_price']
        
        total_pnl = pnl_per_share * shares
        pnl_pct = (pnl_per_share / entry_price) * 100
        
        # Account for leverage effect on P&L
        leveraged_pnl = total_pnl  # P&L is already leveraged due to position size
        leveraged_pnl_pct = pnl_pct * self.leverage
        
        trade_result['pnl'] = leveraged_pnl
        trade_result['pnl_pct'] = leveraged_pnl_pct
        
        # Update portfolio
        self.current_capital += leveraged_pnl
        self.total_pnl += leveraged_pnl
        self.total_trades += 1
        
        if leveraged_pnl > 0:
            self.winning_trades += 1
        else:
            self.losing_trades += 1
        
        return trade_result
    
    def backtest_strategy(self, start_date, end_date):
        """Enhanced backtest with custom percentage-based risk management"""
        current_date = start_date
        self.results = []
        total_trading_days = 0
        qualifying_days = 0
        
        print(f"\n=== BACKTESTING {self.symbol} ===")
        print(f"Period: {start_date} to {end_date}")
        print(f"Strategy: Only days with >0.15% momentum in 11:50-12:10 window")
        print(f"Capital Management: ₹{self.initial_capital:,} with {self.leverage}x leverage")
        print(f"🔴 SL: {self.stop_loss_pct}% | 🟢 TP: {self.take_profit_pct}%")
        print("✨ Enhanced: Breakeven at 0.25% + Trailing at 0.40%")
        print()
        
        while current_date <= end_date:
            if current_date.weekday() < 5:  # Trading days only
                total_trading_days += 1
                print(f"📅 {current_date.strftime('%Y-%m-%d')} | Capital: ₹{self.current_capital:,.2f}", end=" ")
                
                data = self.get_intraday_data(current_date)
                
                if data is not None and not data.empty:
                    if self.check_momentum_criteria(data):
                        qualifying_days += 1
                        print("✅ QUALIFIED", end=" ")
                        
                        signal = self.analyze_signal_window(data)
                        
                        if signal:
                            trade_result = self.execute_trade_with_risk_management(data, signal)
                            
                            if trade_result:
                                result = {
                                    'date': current_date,
                                    'signal': signal,
                                    'trade': trade_result
                                }
                                self.results.append(result)
                                
                                # Display trade result with SL/TP info
                                pnl = trade_result['pnl']
                                pnl_pct = trade_result['pnl_pct']
                                exit_reason = trade_result['exit_reason']
                                
                                # Show actual stock % move (pnl_pct / leverage) instead of leveraged pnl_pct
                                actual_price_pct = pnl_pct / self.leverage
                                
                                if pnl > 0:
                                    print(f"| 🟢 PROFIT: ₹{pnl:,.2f} ({actual_price_pct:.2f}%) | {exit_reason}")
                                else:
                                    print(f"| 🔴 LOSS: ₹{pnl:,.2f} ({actual_price_pct:.2f}%) | {exit_reason}")
                    else:
                        print("❌ No momentum")
                else:
                    print("❌ No data")
            
            current_date += timedelta(days=1)
        
        print(f"\n=== BACKTEST SUMMARY ===")
        print(f"Total trading days: {total_trading_days}")
        print(f"Qualifying days: {qualifying_days}")
        print(f"Trades executed: {len(self.results)}")
        
        return self.results
    
    def analyze_enhanced_results(self):
        """Enhanced results analysis with detailed metrics"""
        if not self.results:
            print("No results to analyze")
            return
        
        print(f"\n{'='*60}")
        print(f"🏆 ENHANCED MOMENTUM STRATEGY PERFORMANCE")
        print(f"{'='*60}")
        
        # Capital Performance
        total_return = self.current_capital - self.initial_capital
        total_return_pct = (total_return / self.initial_capital) * 100
        
        print(f"\n💰 CAPITAL PERFORMANCE:")
        print(f"  Initial Capital:     ₹{self.initial_capital:,}")
        print(f"  Final Capital:       ₹{self.current_capital:,.2f}")
        print(f"  Total P&L:           ₹{total_return:,.2f}")
        print(f"  Total Return:        {total_return_pct:.2f}%")
        
        # Trade Statistics
        win_rate = (self.winning_trades / self.total_trades) * 100 if self.total_trades > 0 else 0
        
        print(f"\n📊 TRADE STATISTICS:")
        print(f"  Total Trades:        {self.total_trades}")
        print(f"  Winning Trades:      {self.winning_trades}")
        print(f"  Losing Trades:       {self.losing_trades}")
        print(f"  Win Rate:            {win_rate:.2f}%")
        
        # Trade Analysis
        if self.results:
            profits = [r['trade']['pnl'] for r in self.results if r['trade']['pnl'] > 0]
            losses = [r['trade']['pnl'] for r in self.results if r['trade']['pnl'] < 0]
            
            avg_profit = np.mean(profits) if profits else 0
            avg_loss = np.mean(losses) if losses else 0
            
            print(f"  Average Profit:      ₹{avg_profit:,.2f}")
            print(f"  Average Loss:        ₹{avg_loss:,.2f}")
            
            if avg_loss != 0:
                profit_factor = abs(avg_profit / avg_loss)
                print(f"  Profit Factor:       {profit_factor:.2f}")
            
            # Enhanced metrics
            breakeven_trades = sum(1 for r in self.results if r['trade'].get('breakeven_triggered', False))
            print(f"  Breakeven Triggered: {breakeven_trades} trades")
        
        # Exit Reason Analysis
        exit_reasons = {}
        for result in self.results:
            reason = result['trade']['exit_reason']
            exit_reasons[reason] = exit_reasons.get(reason, 0) + 1
        
        print(f"\n🎯 EXIT ANALYSIS:")
        for reason, count in exit_reasons.items():
            pct = (count / len(self.results)) * 100
            print(f"  {reason}: {count} trades ({pct:.1f}%)")
        
        # Risk Management Effectiveness
        if self.results:
            trade_durations = [r['trade']['trade_duration_minutes'] for r in self.results]
            avg_duration = np.mean(trade_durations)
            
            risk_reward_ratio = self.take_profit_pct / self.stop_loss_pct
            
            print(f"\n⏱️  ENHANCED RISK MANAGEMENT:")
            print(f"  Average Trade Duration: {avg_duration:.1f} minutes")
            print(f"  🔴 Stop Loss %:          {self.stop_loss_pct}%")
            print(f"  🟢 Take Profit %:        {self.take_profit_pct}%")
            print(f"  📊 Risk:Reward Ratio:    1:{risk_reward_ratio:.2f}")
            print(f"  ✨ Breakeven at:         0.25% profit")
            print(f"  ✨ Trailing starts at:   0.40% profit")
        
        print(f"\n{'='*60}")



# Enhanced main function with trailing stops
def main():
    try:
        import yfinance as yf
    except ImportError:
        print("Installing yfinance...")
        import subprocess
        subprocess.check_call(["pip", "install", "yfinance"])
        import yfinance as yf
    
    # 🎯 STRATEGY CONFIGURATION
    symbol = "CENTRALBK.NS"  # Your stock symbol
    initial_capital = 65000   # Your capital
    leverage = 5              # Your leverage
    stop_loss_pct = 0.35     # 🔴 Stop loss percentage
    take_profit_pct = 0.75   # 🟢 Take profit percentage
    
    # Initialize enhanced strategy
    strategy = EnhancedMomentumStrategy(
        symbol=symbol,
        initial_capital=initial_capital,
        leverage=leverage,
        stop_loss_pct=stop_loss_pct,
        take_profit_pct=take_profit_pct
    )
    
    # Define test period
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=45)
    
    # Run enhanced backtest
    results = strategy.backtest_strategy(start_date, end_date)
    
    # Analyze results
    strategy.analyze_enhanced_results()
    
    # Save detailed results
    if results:
        df_results = []
        for r in results:
            trade = r['trade']
            signal = r['signal']
            
            df_results.append({
                'date': r['date'],
                'signal_direction': signal['direction'],
                'signal_strength': signal['signal_strength'],
                'entry_price': trade['entry_price'],
                'exit_price': trade['exit_price'],
                'exit_reason': trade['exit_reason'],
                'shares': trade['shares'],
                'position_value': trade['position_value'],
                'pnl': trade['pnl'],
                'pnl_pct': trade['pnl_pct'],
                'trade_duration_minutes': trade['trade_duration_minutes'],
                'initial_stop_loss': trade['stop_loss_price'],
                'final_stop_loss': trade.get('final_stop_loss', trade['stop_loss_price']),
                'take_profit_price': trade['take_profit_price'],
                'max_favorable_move': trade.get('max_favorable_move', 0),
                'breakeven_triggered': trade.get('breakeven_triggered', False),
                'sl_percentage': trade['stop_loss_pct'],
                'tp_percentage': trade['take_profit_pct']
            })
        
        results_df = pd.DataFrame(df_results)
        filename = f'{symbol}_enhanced_momentum_results.csv'
        results_df.to_csv(filename, index=False)
        print(f"\n💾 Enhanced results saved to {filename}")



if __name__ == "__main__":
    main()
