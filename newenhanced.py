import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import matplotlib.pyplot as plt


class MomentumStrategy:
    def __init__(self, symbol):
        self.symbol = symbol
        self.results = []
        
    def get_intraday_data(self, date):
        """
        Get 5-minute interval data for a specific date
        """
        try:
            # Create ticker object
            ticker = yf.Ticker(self.symbol)
            
            # Get 5-minute data for the date
            start_date = date
            end_date = date + timedelta(days=1)
            
            data = ticker.history(
                start=start_date,
                end=end_date,
                interval="5m"
            )
            
            return data
        except Exception as e:
            print(f"Error fetching data for {date}: {e}")
            return None
    
    def check_momentum_criteria(self, data, signal_start="11:50", signal_end="12:10"):
        """
        Check if the day meets the minimum momentum criteria (>0.15%)
        Returns True if criteria is met, False otherwise
        """
        if data is None or data.empty:
            return False
            
        # Filter data for signal window
        data.index = pd.to_datetime(data.index)
        
        # Convert times to match data timezone
        signal_data = data.between_time(signal_start, signal_end)
        
        if signal_data.empty:
            return False
            
        # Calculate momentum
        open_price = signal_data['Open'].iloc[0]
        close_price = signal_data['Close'].iloc[-1]
        price_change_pct = ((close_price - open_price) / open_price) * 100
        
        # Return True only if momentum is greater than 0.15%
        return abs(price_change_pct) >= 0.15
    
    def analyze_signal_window(self, data, signal_start="11:50", signal_end="12:10"):
        """
        Analyze momentum in the 11:50-12:10 window
        This method is only called for days that already meet the criteria
        """
        if data is None or data.empty:
            return None
            
        # Filter data for signal window
        data.index = pd.to_datetime(data.index)
        
        # Convert times to match data timezone
        signal_data = data.between_time(signal_start, signal_end)
        
        if signal_data.empty:
            return None
            
        # Calculate momentum indicators
        open_price = signal_data['Open'].iloc[0]
        close_price = signal_data['Close'].iloc[-1]
        high_price = signal_data['High'].max()
        low_price = signal_data['Low'].min()
        
        # Determine signal direction
        price_change = close_price - open_price
        price_change_pct = (price_change / open_price) * 100
        
        # Volume analysis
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
    
    def test_momentum_continuation(self, data, signal, test_start="12:10", test_end="15:30"):
        """
        Test if momentum continues after the signal window
        """
        if signal is None:
            return None
            
        # Get data after signal window for testing
        test_data = data.between_time(test_start, test_end)
        
        if test_data.empty:
            return None
            
        entry_price = signal['close']  # Enter at signal window close
        
        # Calculate returns at different time horizons
        returns = {}
        
        # UPDATED: Added 90 minutes (1hr 30min) and 120 minutes (2hrs)
        for minutes in [10, 20, 30, 60, 90, 120]:  # Test at 10, 20, 30, 60, 90, 120 minutes after signal
            if len(test_data) >= minutes//5:  # 5-minute intervals
                exit_price = test_data['Close'].iloc[minutes//5 - 1]
                return_pct = ((exit_price - entry_price) / entry_price) * 100
                
                # Check if momentum continued in predicted direction
                if signal['direction'] == 'bullish':
                    success = return_pct > 0
                else:
                    success = return_pct < 0
                    
                returns[f'{minutes}min'] = {
                    'return_pct': return_pct,
                    'success': success,
                    'exit_price': exit_price
                }
        
        return returns
    
    def backtest_strategy(self, start_date, end_date):
        """
        Backtest the strategy over a date range
        Only analyze days that meet the momentum criteria
        """
        current_date = start_date
        self.results = []
        total_trading_days = 0
        qualifying_days = 0
        
        print(f"Backtesting {self.symbol} from {start_date} to {end_date}")
        print("Only analyzing days with >0.15% momentum in 11:50-12:10 window\n")
        
        while current_date <= end_date:
            # Skip weekends
            if current_date.weekday() < 5:  # Monday = 0, Friday = 4
                total_trading_days += 1
                print(f"Checking {current_date.strftime('%Y-%m-%d')}...", end=" ")
                
                # Get intraday data
                data = self.get_intraday_data(current_date)
                
                if data is not None and not data.empty:
                    # First check if day meets momentum criteria
                    if self.check_momentum_criteria(data):
                        qualifying_days += 1
                        print("✓ Qualifies - analyzing...")
                        
                        # Only now analyze the signal window in detail
                        signal = self.analyze_signal_window(data)
                        
                        if signal:
                            # Test momentum continuation
                            continuation_results = self.test_momentum_continuation(data, signal)
                            
                            if continuation_results:
                                result = {
                                    'date': current_date,
                                    'signal': signal,
                                    'continuation': continuation_results
                                }
                                self.results.append(result)
                    else:
                        print("✗ Does not meet momentum criteria - skipping")
                else:
                    print("✗ No data available")
            
            current_date += timedelta(days=1)
        
        print(f"\nSummary:")
        print(f"Total trading days checked: {total_trading_days}")
        print(f"Days meeting momentum criteria: {qualifying_days}")
        print(f"Days with complete analysis: {len(self.results)}")
        
        return self.results
    
    def analyze_results(self):
        """
        Analyze backtest results and calculate performance metrics
        """
        if not self.results:
            print("No results to analyze")
            return
            
        print(f"\n=== STRATEGY PERFORMANCE ANALYSIS ===")
        print(f"Total qualifying trading days analyzed: {len(self.results)}")
        print("(Only days with >0.15% momentum in signal window)")
        
        # Analyze by time horizon - UPDATED with new time periods
        time_horizons = ['10min', '20min', '30min', '60min', '90min', '120min']
        
        for horizon in time_horizons:
            valid_trades = [r for r in self.results if horizon in r['continuation']]
            
            if not valid_trades:
                continue
                
            success_rate = sum(1 for r in valid_trades if r['continuation'][horizon]['success']) / len(valid_trades)
            avg_return = np.mean([r['continuation'][horizon]['return_pct'] for r in valid_trades])
            
            bullish_trades = [r for r in valid_trades if r['signal']['direction'] == 'bullish']
            bearish_trades = [r for r in valid_trades if r['signal']['direction'] == 'bearish']
            
            # Display time periods in more readable format
            if horizon == '90min':
                display_name = "1HR 30MIN"
            elif horizon == '120min':
                display_name = "2HR"
            else:
                display_name = horizon.upper()
                
            print(f"\n{display_name} Results:")
            print(f"  Success Rate: {success_rate:.2%}")
            print(f"  Average Return: {avg_return:.2f}%")
            print(f"  Total Trades: {len(valid_trades)}")
            print(f"  Bullish Signals: {len(bullish_trades)}")
            print(f"  Bearish Signals: {len(bearish_trades)}")
            
            if bullish_trades:
                bull_success = sum(1 for r in bullish_trades if r['continuation'][horizon]['success']) / len(bullish_trades)
                bull_avg_return = np.mean([r['continuation'][horizon]['return_pct'] for r in bullish_trades])
                print(f"  Bullish Success Rate: {bull_success:.2%}")
                print(f"  Bullish Avg Return: {bull_avg_return:.2f}%")
                
            if bearish_trades:
                bear_success = sum(1 for r in bearish_trades if r['continuation'][horizon]['success']) / len(bearish_trades)
                bear_avg_return = np.mean([r['continuation'][horizon]['return_pct'] for r in bearish_trades])
                print(f"  Bearish Success Rate: {bear_success:.2%}")
                print(f"  Bearish Avg Return: {bear_avg_return:.2f}%")


# Example usage
def main():
    # Install required package
    try:
        import yfinance as yf
    except ImportError:
        print("Installing yfinance...")
        import subprocess
        subprocess.check_call(["pip", "install", "yfinance"])
        import yfinance as yf
    
    # Test the strategy on Indian stock
    symbol = "APOLLOHOSP.NS"  # Tata Motors on NSE
    strategy = MomentumStrategy(symbol)
    
    # Define test period (last 30 trading days)
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=45)  # Go back further to get ~30 trading days
    
    # Run backtest - removed min_signal_strength parameter
    results = strategy.backtest_strategy(start_date, end_date)
    
    # Analyze results
    strategy.analyze_results()
    
    # Optional: Save results to CSV
    if results:
        df_results = []
        for r in results:
            for horizon in ['10min', '20min', '30min', '60min', '90min', '120min']:
                if horizon in r['continuation']:
                    df_results.append({
                        'date': r['date'],
                        'direction': r['signal']['direction'],
                        'signal_strength': r['signal']['signal_strength'],
                        'horizon': horizon,
                        'return_pct': r['continuation'][horizon]['return_pct'],
                        'success': r['continuation'][horizon]['success']
                    })
        
        results_df = pd.DataFrame(df_results)
        results_df.to_csv(f'{symbol}_momentum_strategy_results.csv', index=False)
        print(f"\nResults saved to {symbol}_momentum_strategy_results.csv")


if __name__ == "__main__":
    main()
